#!/usr/bin/env python3
"""cronnext - explain a cron expression and list its next run times.

Cron expressions are compact and easy to get wrong, especially the
day-of-month / day-of-week rule: when both fields are restricted,
a day matches if *either* one matches, not both. cronnext parses a
standard 5-field expression, prints what each field means, and
lists the next times it would fire:

    $ cronnext.py "*/15 9-17 * * MON-FRI" --count 3
    minute        */15          -> 0, 15, 30, 45
    hour          9-17          -> 9, 10, 11, 12, 13, 14, 15, 16, 17
    day of month  *             -> every day
    month         *             -> every month
    day of week   MON-FRI       -> Mon, Tue, Wed, Thu, Fri

    Next 3 run(s) after 2026-12-15 09:42:
      2026-12-15 09:45  Tue
      2026-12-15 10:00  Tue
      2026-12-15 10:15  Tue

    cronnext.py "0 0 29 2 *"            # leap day only
    cronnext.py "30 2 1 * MON"          # 1st of month OR any Monday
    cronnext.py "@daily"                # 0 0 * * *
    cronnext.py "0 9 * * 1" --from 2026-12-15T08:00 --count 5

Supported syntax per field: `*`, single values, comma lists
(`1,15`), ranges (`9-17`), steps (`*/15`, `9-17/2`, `2/3` meaning
2-max/3), and three-letter names for month (JAN-DEC) and day of
week (SUN-SAT). Day of week accepts 0 and 7 for Sunday. The
aliases @hourly, @daily, @midnight, @weekly, @monthly, @yearly
and @annually are expanded first.

Run times are searched day by day rather than minute by minute,
so even a leap-day expression resolves instantly, and the search
gives up after 8 years with a clear error instead of looping
forever on an impossible date like 31 February.

Exit codes: 0 = ok, 2 = bad expression or bad arguments.
Stdlib only, no dependencies.
"""

import argparse
import sys
from datetime import datetime, timedelta

MONTH_NAMES = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}
DOW_NAMES = {
    "SUN": 0, "MON": 1, "TUE": 2, "WED": 3,
    "THU": 4, "FRI": 5, "SAT": 6,
}
ALIASES = {
    "@hourly": "0 * * * *",
    "@daily": "0 0 * * *",
    "@midnight": "0 0 * * *",
    "@weekly": "0 0 * * 0",
    "@monthly": "0 0 1 * *",
    "@yearly": "0 0 1 1 *",
    "@annually": "0 0 1 1 *",
}

# (label, low, high, names) for each of the five fields. Day of
# week allows 7 as a second spelling of Sunday, folded to 0 later.
FIELDS = [
    ("minute", 0, 59, {}),
    ("hour", 0, 23, {}),
    ("day of month", 1, 31, {}),
    ("month", 1, 12, MONTH_NAMES),
    ("day of week", 0, 7, DOW_NAMES),
]

DOW_LABELS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
MONTH_LABELS = [
    "", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]

MAX_SEARCH_DAYS = 8 * 366  # covers two leap cycles, then give up


class CronError(ValueError):
    """Raised for any malformed cron expression."""


def parse_value(token, label, low, high, names):
    upper = token.upper()
    if upper in names:
        return names[upper]
    if not token.isdigit():
        raise CronError(
            f"{label}: {token!r} is not a number"
            + (f" or one of {', '.join(names)}" if names else "")
        )
    value = int(token)
    if not low <= value <= high:
        raise CronError(f"{label}: {value} is outside {low}-{high}")
    return value


def parse_field(text, label, low, high, names):
    """Return the set of values one field matches."""
    values = set()
    for part in text.split(","):
        if not part:
            raise CronError(f"{label}: empty item in list {text!r}")
        base, slash, step_text = part.partition("/")
        step = 1
        if slash:
            if not step_text.isdigit() or int(step_text) == 0:
                raise CronError(f"{label}: step in {part!r} must be a positive number")
            step = int(step_text)
        if base == "*":
            start, end = low, high
        elif "-" in base:
            start_text, _, end_text = base.partition("-")
            start = parse_value(start_text, label, low, high, names)
            end = parse_value(end_text, label, low, high, names)
            if start > end:
                raise CronError(f"{label}: range {base!r} starts after it ends")
        elif base:
            start = parse_value(base, label, low, high, names)
            # "2/3" means "from 2 to the maximum, every 3".
            end = high if slash else start
        else:
            raise CronError(f"{label}: missing value before '/' in {part!r}")
        values.update(range(start, end + 1, step))
    return values


class CronSchedule:
    """A parsed 5-field cron expression."""

    def __init__(self, expression):
        original = expression.strip()
        expanded = ALIASES.get(original.lower(), original)
        parts = expanded.split()
        if len(parts) != 5:
            raise CronError(
                f"expected 5 fields (minute hour day-of-month month "
                f"day-of-week), got {len(parts)} in {expression!r}"
            )
        self.expression = expanded
        self.raw_fields = parts
        parsed = [
            parse_field(text, label, low, high, names)
            for text, (label, low, high, names) in zip(parts, FIELDS)
        ]
        self.minutes, self.hours, self.dom, self.months, dow = parsed
        self.dow = {0 if day == 7 else day for day in dow}
        # A field counts as restricted unless it is exactly "*".
        # "*/1" covers everything too, but cron treats it as
        # restricted for the dom/dow OR rule, and so do we.
        self.dom_restricted = parts[2] != "*"
        self.dow_restricted = parts[4] != "*"
        self.times = sorted(
            (hour, minute) for hour in self.hours for minute in self.minutes
        )

    def day_matches(self, day):
        """Whether the date part of `day` (a datetime) can fire."""
        if day.month not in self.months:
            return False
        dom_ok = day.day in self.dom
        # Python: Monday=0..Sunday=6. Cron: Sunday=0..Saturday=6.
        cron_dow = (day.weekday() + 1) % 7
        dow_ok = cron_dow in self.dow
        if self.dom_restricted and self.dow_restricted:
            return dom_ok or dow_ok
        if self.dom_restricted:
            return dom_ok
        if self.dow_restricted:
            return dow_ok
        return True

    def next_runs(self, after, count):
        """The next `count` run times strictly after `after`."""
        runs = []
        day = after.replace(hour=0, minute=0, second=0, microsecond=0)
        for _ in range(MAX_SEARCH_DAYS):
            if self.day_matches(day):
                for hour, minute in self.times:
                    candidate = day.replace(hour=hour, minute=minute)
                    if candidate > after:
                        runs.append(candidate)
                        if len(runs) == count:
                            return runs
            day += timedelta(days=1)
        raise CronError(
            f"{self.expression!r} has no run time within "
            f"{MAX_SEARCH_DAYS // 366} years (impossible date?)"
        )

    def explain(self):
        lines = []
        described = [
            sorted(self.minutes),
            sorted(self.hours),
            sorted(self.dom),
            sorted(self.months),
            sorted(self.dow),
        ]
        for (label, low, high, _names), raw, values in zip(
            FIELDS, self.raw_fields, described
        ):
            if raw == "*":
                meaning = f"every {label}" if label != "day of month" else "every day"
            elif label == "day of week":
                meaning = ", ".join(DOW_LABELS[v] for v in values)
            elif label == "month":
                meaning = ", ".join(MONTH_LABELS[v] for v in values)
            else:
                meaning = ", ".join(str(v) for v in values)
            lines.append(f"{label:<13} {raw:<13} -> {meaning}")
        if self.dom_restricted and self.dow_restricted:
            lines.append(
                "note: day of month and day of week are both set, "
                "so a day matches if either one matches"
            )
        return lines


def parse_from(text):
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        raise CronError(
            f"--from {text!r} is not an ISO date/time, "
            f"try 2026-12-15T09:42"
        ) from None


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Explain a cron expression and list its next run times."
    )
    parser.add_argument(
        "expression",
        help='5-field cron expression, e.g. "*/15 9-17 * * MON-FRI", or @daily',
    )
    parser.add_argument(
        "--count", type=int, default=5,
        help="how many upcoming run times to list (default 5)",
    )
    parser.add_argument(
        "--from", dest="start", metavar="ISO",
        help="list runs after this ISO date/time (default: now)",
    )
    args = parser.parse_args(argv)

    if args.count < 1:
        parser.error("--count must be at least 1")

    try:
        schedule = CronSchedule(args.expression)
        start = parse_from(args.start) if args.start else datetime.now()
        runs = schedule.next_runs(start, args.count)
    except CronError as exc:
        print(f"cronnext: {exc}", file=sys.stderr)
        return 2

    for line in schedule.explain():
        print(line)
    print()
    print(f"Next {len(runs)} run(s) after {start:%Y-%m-%d %H:%M}:")
    for run in runs:
        print(f"  {run:%Y-%m-%d %H:%M}  {DOW_LABELS[(run.weekday() + 1) % 7]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
