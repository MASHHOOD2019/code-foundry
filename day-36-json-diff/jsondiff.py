#!/usr/bin/env python3
"""jsondiff - structural diff for two JSON files.

Plain `diff` compares JSON as text, so reordered keys, reindented
blocks and 1.0 vs 1 all look like changes. jsondiff parses both
files and compares the values, reporting each real difference once
with its path:

    $ jsondiff.py old.json new.json
    ~ $.server.port: 8080 -> 9090
    - $.server.debug: true
    + $.server.tls.enabled: true
    ~ $.tags[1]: "beta" -> "stable"
    4 difference(s): 1 added, 1 removed, 2 changed

    jsondiff.py config.json config.prod.json --ignore updated_at,request_id
    jsondiff.py before.json after.json --tolerance 0.001
    jsondiff.py a.json b.json --unordered        # arrays as multisets
    jsondiff.py a.json - < b.json                # one side from stdin
    jsondiff.py a.json b.json --json report.json # machine-readable

Paths use $.a.b[0] notation; keys that are not plain identifiers
are written as $["odd key"]. A value whose type changed (say a
string became a number) is one "changed" entry, not an add plus a
remove. --ignore takes key names to skip at any depth, for the
timestamps and request ids that change on every run. --tolerance
treats numbers within that absolute distance as equal, for float
output that wobbles in the last decimal. --unordered compares
arrays as multisets, so a reordered list is not a difference but
a duplicated or dropped element still is. Duplicate keys in one
object are warned about on stderr (the last value wins, as most
parsers do) instead of being silently swallowed.

Exit codes: 0 = identical, 1 = differences found, 2 = bad usage
or unreadable/invalid JSON. Stdlib only, no dependencies.
"""

import argparse
import json
import math
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
MAX_VALUE_CHARS = 80


@dataclass
class Change:
    kind: str  # "added", "removed" or "changed"
    path: str
    old: object = None
    new: object = None


@dataclass
class Options:
    ignore: set = field(default_factory=set)
    tolerance: float = 0.0
    unordered: bool = False


def type_name(value):
    # bool is a subclass of int, so it must be checked first.
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    return "object"


def child_path(path, key):
    if IDENT.match(key):
        return f"{path}.{key}"
    return f"{path}[{json.dumps(key, ensure_ascii=False)}]"


def numbers_equal(old, new, tolerance):
    if isinstance(old, bool) or isinstance(new, bool):
        return old is new
    if tolerance > 0:
        return math.isclose(old, new, rel_tol=0.0, abs_tol=tolerance)
    return old == new


def canonical(value):
    """Stable string form, for multiset comparison of array items."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


def diff(old, new, path, opts, changes):
    old_type, new_type = type_name(old), type_name(new)
    if old_type != new_type:
        changes.append(Change("changed", path, old, new))
        return

    if old_type == "object":
        for key in sorted(set(old) | set(new)):
            if key in opts.ignore:
                continue
            here = child_path(path, key)
            if key not in old:
                changes.append(Change("added", here, None, new[key]))
            elif key not in new:
                changes.append(Change("removed", here, old[key], None))
            else:
                diff(old[key], new[key], here, opts, changes)
    elif old_type == "array":
        if opts.unordered:
            diff_unordered(old, new, path, opts, changes)
        else:
            for i in range(max(len(old), len(new))):
                here = f"{path}[{i}]"
                if i >= len(old):
                    changes.append(Change("added", here, None, new[i]))
                elif i >= len(new):
                    changes.append(Change("removed", here, old[i], None))
                else:
                    diff(old[i], new[i], here, opts, changes)
    elif old_type == "number":
        if not numbers_equal(old, new, opts.tolerance):
            changes.append(Change("changed", path, old, new))
    elif old != new:
        changes.append(Change("changed", path, old, new))


def diff_unordered(old, new, path, opts, changes):
    old_counts = Counter(canonical(v) for v in old)
    new_counts = Counter(canonical(v) for v in new)
    # Keep one representative value per canonical form for display.
    representative = {}
    for value in old + new:
        representative.setdefault(canonical(value), value)
    for form in sorted((old_counts - new_counts).elements()):
        changes.append(Change("removed", path, representative[form], None))
    for form in sorted((new_counts - old_counts).elements()):
        changes.append(Change("added", path, None, representative[form]))


def load_json(source, label):
    """Parse JSON from a path (or '-' for stdin), warning on dup keys."""
    duplicates = []

    def no_duplicates(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                duplicates.append(key)
            obj[key] = value
        return obj

    try:
        text = sys.stdin.read() if source == "-" else Path(source).read_text(
            encoding="utf-8"
        )
    except OSError as exc:
        raise ValueError(f"cannot read {label} ({source}): {exc.strerror or exc}")
    try:
        value = json.loads(text, object_pairs_hook=no_duplicates)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"invalid JSON in {label} ({source}): line {exc.lineno}, "
            f"column {exc.colno}: {exc.msg}"
        )
    except RecursionError:
        raise ValueError(f"{label} ({source}) is nested too deeply to parse")
    for key in sorted(set(duplicates)):
        print(
            f"warning: duplicate key {key!r} in {label} ({source}); "
            "last value wins",
            file=sys.stderr,
        )
    return value


def show(value):
    text = json.dumps(value, ensure_ascii=False, sort_keys=True)
    if len(text) > MAX_VALUE_CHARS:
        text = text[: MAX_VALUE_CHARS - 3] + "..."
    return text


def render_text(changes):
    marks = {"added": "+", "removed": "-", "changed": "~"}
    lines = []
    for change in changes:
        if change.kind == "added":
            lines.append(f"+ {change.path}: {show(change.new)}")
        elif change.kind == "removed":
            lines.append(f"- {change.path}: {show(change.old)}")
        else:
            lines.append(
                f"~ {change.path}: {show(change.old)} -> {show(change.new)}"
            )
    counts = Counter(c.kind for c in changes)
    lines.append(
        f"{len(changes)} difference(s): {counts['added']} added, "
        f"{counts['removed']} removed, {counts['changed']} changed"
    )
    return "\n".join(lines)


def render_json(changes):
    return {
        "identical": not changes,
        "summary": {
            "total": len(changes),
            **{
                kind: sum(1 for c in changes if c.kind == kind)
                for kind in ("added", "removed", "changed")
            },
        },
        "changes": [
            {
                "kind": c.kind,
                "path": c.path,
                "old": c.old if c.kind != "added" else None,
                "new": c.new if c.kind != "removed" else None,
            }
            for c in changes
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Structural diff for two JSON files."
    )
    parser.add_argument("old", help="first JSON file ('-' for stdin)")
    parser.add_argument("new", help="second JSON file ('-' for stdin)")
    parser.add_argument(
        "--ignore",
        action="append",
        default=[],
        metavar="KEYS",
        help="comma-separated key names to skip at any depth (repeatable)",
    )
    parser.add_argument(
        "--tolerance",
        type=float,
        default=0.0,
        metavar="N",
        help="numbers within this absolute distance count as equal",
    )
    parser.add_argument(
        "--unordered",
        action="store_true",
        help="compare arrays as multisets (order does not matter)",
    )
    parser.add_argument(
        "--json",
        metavar="FILE",
        help="also write the diff as JSON to FILE ('-' for stdout only)",
    )
    args = parser.parse_args(argv)

    if args.old == "-" and args.new == "-":
        parser.error("only one side can come from stdin")
    if args.tolerance < 0:
        parser.error("--tolerance must not be negative")

    ignore = set()
    for group in args.ignore:
        ignore.update(k.strip() for k in group.split(",") if k.strip())
    opts = Options(ignore=ignore, tolerance=args.tolerance,
                   unordered=args.unordered)

    try:
        old = load_json(args.old, "old")
        new = load_json(args.new, "new")
    except ValueError as exc:
        print(f"jsondiff: {exc}", file=sys.stderr)
        return 2

    changes = []
    try:
        diff(old, new, "$", opts, changes)
    except RecursionError:
        print("jsondiff: input is nested too deeply to compare",
              file=sys.stderr)
        return 2

    if args.json == "-":
        print(json.dumps(render_json(changes), indent=2, ensure_ascii=False))
    else:
        print("identical" if not changes else render_text(changes))
        if args.json:
            try:
                Path(args.json).write_text(
                    json.dumps(render_json(changes), indent=2,
                               ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )
            except OSError as exc:
                print(f"jsondiff: cannot write {args.json}: "
                      f"{exc.strerror or exc}", file=sys.stderr)
                return 2
    return 1 if changes else 0


if __name__ == "__main__":
    sys.exit(main())
