#!/usr/bin/env python3
"""csvprofile - profile a CSV file before you trust it.

Point it at any CSV/TSV export and it reports what is actually in
there: row and column counts, ragged and duplicate rows, and for
every column the inferred type (integer, float, boolean, date or
string), null count, distinct count, most common values, and the
stats that fit the type (min/max/mean/median/stdev for numbers,
min/max for dates, length range for strings). Handy as a first
look at an unfamiliar dataset, or as a sanity check after an ETL
job changes shape.

    csvprofile.py data.csv
    csvprofile.py data.tsv --top 3
    csvprofile.py export.csv --columns id,amount,created_at
    csvprofile.py raw.csv --no-header --json report.json

The delimiter is sniffed from the first chunk of the file unless
--delimiter is given (use '\\t' for tab). Common null spellings
('', 'NA', 'N/A', 'null', 'none', 'nan') count as missing, in any
case. A column is typed only when every non-null value parses as
that type, so one stray 'unknown' in a numeric column honestly
downgrades it to string instead of silently dropping the value.
Rows with the wrong number of fields are counted as ragged and
padded/truncated so profiling can continue.

Exit codes: 0 = profiled, 2 = bad usage or unreadable file.
Stdlib only, no dependencies.
"""

import argparse
import csv
import json
import math
import statistics
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

# Author: Mashhood Ali

NULL_TOKENS = {"", "na", "n/a", "null", "none", "nan"}
BOOL_TOKENS = {"true", "false", "yes", "no"}
DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%d-%m-%Y", "%d/%m/%Y",
                "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S")


def parse_int(value):
    try:
        return int(value)
    except ValueError:
        return None


def parse_float(value):
    try:
        number = float(value)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def parse_date(value):
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


class Column:
    """Running profile of one column, fed value by value."""

    def __init__(self, name):
        self.name = name
        self.total = 0
        self.nulls = 0
        self.values = Counter()
        self.numbers = []
        self.dates = []
        self.all_int = True
        self.all_float = True
        self.all_bool = True
        self.all_date = True
        self.min_len = None
        self.max_len = 0

    def add(self, raw):
        self.total += 1
        value = raw.strip()
        if value.lower() in NULL_TOKENS:
            self.nulls += 1
            return
        self.values[value] += 1
        self.min_len = len(value) if self.min_len is None \
            else min(self.min_len, len(value))
        self.max_len = max(self.max_len, len(value))

        as_int = parse_int(value)
        as_float = parse_float(value)
        as_date = parse_date(value)
        if as_int is None:
            self.all_int = False
        if as_float is None:
            self.all_float = False
        else:
            self.numbers.append(as_float)
        if value.lower() not in BOOL_TOKENS:
            self.all_bool = False
        if as_date is None:
            self.all_date = False
        else:
            self.dates.append(as_date)

    @property
    def kind(self):
        if not self.values:
            return "empty"
        if self.all_int:
            return "integer"
        if self.all_float:
            return "float"
        if self.all_bool:
            return "boolean"
        if self.all_date:
            return "date"
        return "string"

    def report(self, top):
        kind = self.kind
        out = {
            "name": self.name,
            "type": kind,
            "nulls": self.nulls,
            "null_pct": round(100.0 * self.nulls / self.total, 1)
                        if self.total else 0.0,
            "distinct": len(self.values),
            "top": [{"value": v, "count": c}
                    for v, c in self.values.most_common(top)],
        }
        if kind in ("integer", "float") and self.numbers:
            nums = self.numbers
            out["min"] = min(nums)
            out["max"] = max(nums)
            out["mean"] = round(statistics.fmean(nums), 4)
            out["median"] = statistics.median(nums)
            out["stdev"] = round(statistics.pstdev(nums), 4) \
                if len(nums) > 1 else 0.0
            if kind == "integer":
                out["min"] = int(out["min"])
                out["max"] = int(out["max"])
        elif kind == "date" and self.dates:
            out["min"] = min(self.dates).isoformat()
            out["max"] = max(self.dates).isoformat()
        elif kind == "string":
            out["min_length"] = self.min_len
            out["max_length"] = self.max_len
        return out


def sniff_delimiter(sample, fallback=","):
    try:
        return csv.Sniffer().sniff(sample, delimiters=",\t;|").delimiter
    except csv.Error:
        return fallback


def profile(path, delimiter=None, header=True, only=None):
    text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    if not text.strip():
        raise ValueError("file is empty")
    if delimiter is None:
        delimiter = sniff_delimiter(text[:8192])

    rows = list(csv.reader(text.splitlines(), delimiter=delimiter))
    if header:
        names = [name.strip() or f"column_{i + 1}"
                 for i, name in enumerate(rows[0])]
        data = rows[1:]
    else:
        names = [f"column_{i + 1}" for i in range(len(rows[0]))]
        data = rows
    width = len(names)

    if only:
        wanted = [name.strip() for name in only.split(",") if name.strip()]
        missing = [name for name in wanted if name not in names]
        if missing:
            raise ValueError(f"unknown column(s): {', '.join(missing)}")
        keep = [names.index(name) for name in wanted]
    else:
        keep = list(range(width))

    columns = [Column(names[i]) for i in keep]
    ragged = 0
    seen_rows = Counter()
    for row in data:
        if not row or all(not cell.strip() for cell in row):
            continue
        if len(row) != width:
            ragged += 1
            row = (row + [""] * width)[:width]
        seen_rows[tuple(row)] += 1
        for column, index in zip(columns, keep):
            column.add(row[index])

    total_rows = sum(seen_rows.values())
    duplicates = sum(count - 1 for count in seen_rows.values() if count > 1)
    return {
        "file": str(path),
        "delimiter": delimiter,
        "rows": total_rows,
        "columns": width,
        "ragged_rows": ragged,
        "duplicate_rows": duplicates,
        "profile": columns,
    }


def print_report(result, top):
    delim = {"\t": "tab"}.get(result["delimiter"], result["delimiter"])
    print(f"{result['file']}: {result['rows']} row(s), "
          f"{result['columns']} column(s), delimiter {delim!r}")
    print(f"ragged rows: {result['ragged_rows']}, "
          f"duplicate rows: {result['duplicate_rows']}")
    for column in result["profile"]:
        info = column.report(top)
        print(f"\n{info['name']} ({info['type']})")
        print(f"  nulls: {info['nulls']} ({info['null_pct']}%), "
              f"distinct: {info['distinct']}")
        if "mean" in info:
            print(f"  min {info['min']}, max {info['max']}, "
                  f"mean {info['mean']}, median {info['median']}, "
                  f"stdev {info['stdev']}")
        elif info["type"] == "date":
            print(f"  range: {info['min']} .. {info['max']}")
        elif info["type"] == "string":
            print(f"  length: {info['min_length']}..{info['max_length']}")
        if info["top"]:
            shown = ", ".join(f"{item['value']} x{item['count']}"
                              for item in info["top"])
            print(f"  top: {shown}")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Profile a CSV file: types, nulls, distinct "
                    "counts and per-column stats.")
    parser.add_argument("file", help="CSV/TSV file to profile")
    parser.add_argument("--delimiter",
                        help="field delimiter (default: sniffed; "
                             "use '\\t' for tab)")
    parser.add_argument("--no-header", action="store_true",
                        help="first row is data, not column names")
    parser.add_argument("--columns",
                        help="comma-separated column names to profile")
    parser.add_argument("--top", type=int, default=5,
                        help="most common values per column (default 5)")
    parser.add_argument("--json", metavar="PATH",
                        help="also write the report as JSON")
    args = parser.parse_args(argv)

    if args.top < 0:
        parser.error("--top must be >= 0")
    delimiter = args.delimiter
    if delimiter == r"\t":
        delimiter = "\t"
    if delimiter is not None and len(delimiter) != 1:
        parser.error("--delimiter must be a single character")

    try:
        result = profile(args.file, delimiter=delimiter,
                         header=not args.no_header, only=args.columns)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print_report(result, args.top)
    if args.json:
        payload = {key: value for key, value in result.items()
                   if key != "profile"}
        payload["profile"] = [column.report(args.top)
                              for column in result["profile"]]
        try:
            Path(args.json).write_text(
                json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        except OSError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        print(f"\nwrote {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
