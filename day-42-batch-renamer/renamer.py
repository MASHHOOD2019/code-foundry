#!/usr/bin/env python3
"""renamer - batch-rename files with a regex, safely.

Renaming a folder of files by hand is slow; renaming it with a
one-liner is how files get clobbered. The usual failure modes are
two files mapping to the same new name, a new name that already
exists, and a swap (a -> b, b -> a) where the first rename
overwrites the second file. renamer plans the whole batch first,
refuses the batch if any of that would happen, and only then
renames -- in two phases through temporary names, so swaps and
chains (a -> b, b -> c) work instead of destroying data.

    $ renamer.py ~/Photos --find 'IMG_(\\d+)' --replace 'trip-{n:03d}'
    IMG_2041.jpg -> trip-001.jpg
    IMG_2042.jpg -> trip-002.jpg
    2 file(s) would be renamed. Re-run with --apply to do it.

Nothing changes without --apply. An applied batch writes an undo
log (.renamer_undo.json in the target folder); --undo reverses
the last applied batch, again only after checking that every
file is where the log says it should be.

The replacement template supports regex backreferences (\\1, \\g<name>)
plus {n} / {n:03d} for a running counter (see --start / --step),
{stem} for the name without extension, {ext} for the extension
including the dot, and {name} for the full original name. The
regex is matched against the full file name, extension included.

Exit codes: 0 = ok (including a clean dry run), 1 = the plan has
conflicts and nothing was renamed, 2 = bad arguments or I/O error.
Stdlib only, no dependencies.
"""

import argparse
import json
import os
import re
import sys
import tempfile
import uuid
from pathlib import Path

UNDO_NAME = ".renamer_undo.json"
COUNTER_RE = re.compile(r"\{n(?::([^{}]+))?\}")
PLACEHOLDER_RE = re.compile(r"\{(stem|ext|name)\}")


class PlanError(Exception):
    """The batch cannot be applied as planned."""


def expand_template(template, match, path, counter):
    """Expand one replacement template for one file.

    Counter and name placeholders are substituted first, then the
    regex backreferences via match.expand, so a literal brace in a
    captured group is never mistaken for a placeholder.
    """
    def counter_sub(m):
        spec = m.group(1)
        try:
            return format(counter, spec) if spec else str(counter)
        except (ValueError, TypeError) as exc:
            raise PlanError(f"bad counter format {{n:{spec}}}: {exc}") from exc

    text = COUNTER_RE.sub(counter_sub, template)
    values = {"stem": path.stem, "ext": path.suffix, "name": path.name}
    text = PLACEHOLDER_RE.sub(lambda m: values[m.group(1)], text)
    try:
        return match.expand(text)
    except (re.error, IndexError) as exc:
        raise PlanError(f"bad replacement template: {exc}") from exc


def collect_files(root, recursive, extensions):
    """Files to consider, sorted so numbering is deterministic."""
    paths = root.rglob("*") if recursive else root.iterdir()
    files = [p for p in paths if p.is_file() and p.name != UNDO_NAME]
    if extensions:
        wanted = {e.lower().lstrip(".") for e in extensions}
        files = [p for p in files if p.suffix.lower().lstrip(".") in wanted]
    return sorted(files, key=lambda p: str(p.relative_to(root)))


def build_plan(files, pattern, template, start, step):
    """Return [(source, target), ...] for files whose name changes."""
    plan = []
    counter = start
    for path in files:
        match = pattern.search(path.name)
        if match is None:
            continue
        new_name = expand_template(template, match, path, counter)
        counter += step
        if (not new_name or new_name in (".", "..")
                or "/" in new_name or "\\" in new_name or "\0" in new_name):
            raise PlanError(
                f"{path.name}: new name {new_name!r} is empty or escapes its folder")
        if new_name != path.name:
            plan.append((path, path.with_name(new_name)))
    return plan


def check_plan(plan):
    """Collect every reason this batch must not run. Empty = safe."""
    problems = []
    sources = {src for src, _ in plan}
    seen_targets = {}
    for src, dst in plan:
        if not dst.name or dst.name in (".", ".."):
            problems.append(f"{src.name}: new name is empty or invalid")
            continue
        if "/" in dst.name or "\\" in dst.name or "\0" in dst.name:
            problems.append(f"{src.name}: new name {dst.name!r} contains a path separator")
            continue
        if dst in seen_targets:
            problems.append(
                f"{src.name} and {seen_targets[dst].name} both rename to {dst.name}")
        seen_targets.setdefault(dst, src)
        # A target that exists is fine only if it is itself being
        # renamed away in this batch (swap/chain); the two-phase
        # rename below makes that safe.
        if dst.exists() and dst not in sources:
            problems.append(f"{src.name}: target {dst.name} already exists")
        if not src.exists():
            problems.append(f"{src.name}: source no longer exists")
    return problems


def apply_plan(plan, root):
    """Rename in two phases so swaps and chains cannot clobber.

    Phase 1 moves every source to a unique temporary name in the
    same directory; phase 2 moves each temporary to its target.
    If phase 2 fails partway, files already at their target stay
    there and the undo log still describes the full batch.
    """
    staged = []
    for src, dst in plan:
        tmp = src.with_name(f".renamer-tmp-{uuid.uuid4().hex}")
        os.rename(src, tmp)
        staged.append((tmp, dst))
    for tmp, dst in staged:
        os.rename(tmp, dst)
    log = {
        "root": str(root),
        "renames": [
            {"from": str(src.relative_to(root)), "to": str(dst.relative_to(root))}
            for src, dst in plan
        ],
    }
    (root / UNDO_NAME).write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")


def undo(root):
    """Reverse the last applied batch recorded in root."""
    log_path = root / UNDO_NAME
    if not log_path.exists():
        raise PlanError(f"no undo log at {log_path}")
    try:
        log = json.loads(log_path.read_text(encoding="utf-8"))
        pairs = [(root / entry["to"], root / entry["from"]) for entry in log["renames"]]
    except (ValueError, KeyError, TypeError) as exc:
        raise PlanError(f"undo log is unreadable: {exc}") from exc
    problems = check_plan(pairs)
    if problems:
        raise PlanError("cannot undo:\n  " + "\n  ".join(problems))
    apply_plan(pairs, root)
    log_path.unlink()
    return pairs


def self_test():
    """Exercise numbering, swaps, conflict refusal and undo."""
    checks = 0

    def expect(condition, label):
        nonlocal checks
        checks += 1
        if not condition:
            raise AssertionError(label)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name in ("IMG_2041.jpg", "IMG_2042.jpg", "notes.txt"):
            (root / name).write_text(name, encoding="utf-8")

        plan = build_plan(collect_files(root, False, ["jpg"]),
                          re.compile(r"IMG_(\d+)"), "trip-{n:03d}{ext}", 1, 1)
        expect([d.name for _, d in plan] == ["trip-001.jpg", "trip-002.jpg"],
               "numbering with extension placeholder")
        expect(check_plan(plan) == [], "clean plan has no problems")
        apply_plan(plan, root)
        expect((root / "trip-001.jpg").read_text() == "IMG_2041.jpg",
               "content follows the rename")
        expect((root / UNDO_NAME).exists(), "undo log written")

        undo(root)
        expect((root / "IMG_2041.jpg").exists() and not (root / UNDO_NAME).exists(),
               "undo restores names and removes the log")

        # A swap must not clobber either file.
        (root / "a.txt").write_text("A", encoding="utf-8")
        (root / "b.txt").write_text("B", encoding="utf-8")
        swap = [(root / "a.txt", root / "b.txt"), (root / "b.txt", root / "a.txt")]
        expect(check_plan(swap) == [], "swap is allowed")
        apply_plan(swap, root)
        expect((root / "a.txt").read_text() == "B", "swap keeps both files")
        expect((root / "b.txt").read_text() == "A", "swap keeps both files")

        # Two files mapping to one name, and a target that already
        # exists outside the batch, are both refused.
        clash = [(root / "a.txt", root / "same.txt"),
                 (root / "b.txt", root / "same.txt")]
        expect(any("both rename to" in p for p in check_plan(clash)),
               "duplicate target refused")
        occupied = [(root / "a.txt", root / "notes.txt")]
        expect(any("already exists" in p for p in check_plan(occupied)),
               "existing target refused")
        try:
            build_plan([root / "a.txt"], re.compile("a"), "../evil", 1, 1)
            expect(False, "escaping name refused")
        except PlanError:
            expect(True, "escaping name refused")

        # Backreferences and {stem} together.
        plan = build_plan([root / "report-final.pdf"],
                          re.compile(r"(.+)-final"), r"\1-v2-{stem}{ext}", 1, 1)
        expect(plan[0][1].name == "report-v2-report-final.pdf",
               "backreference plus placeholders")

    print(f"All renamer checks passed ({checks} checks).")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Batch-rename files with a regex. Dry run unless --apply.")
    parser.add_argument("directory", nargs="?", default=".",
                        help="folder to rename in (default: current folder)")
    parser.add_argument("--find", help="regex matched against each file name")
    parser.add_argument("--replace",
                        help="replacement template: \\1 backrefs, {n:03d} counter, "
                             "{stem}, {ext}, {name}")
    parser.add_argument("--start", type=int, default=1, help="counter start (default 1)")
    parser.add_argument("--step", type=int, default=1, help="counter step (default 1)")
    parser.add_argument("--ext", action="append", default=[],
                        help="only rename files with this extension (repeatable)")
    parser.add_argument("--recursive", action="store_true",
                        help="include subfolders (renames stay in their own folder)")
    parser.add_argument("--apply", action="store_true",
                        help="actually rename; without it this is a dry run")
    parser.add_argument("--undo", action="store_true",
                        help="reverse the last applied batch in the folder")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--self-test", action="store_true",
                        help="run the built-in checks in a temp folder and exit")
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()

    root = Path(args.directory).expanduser().resolve()
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 2

    try:
        if args.undo:
            pairs = undo(root)
            for src, dst in pairs:
                print(f"{src.name} -> {dst.name}")
            print(f"Undid {len(pairs)} rename(s).")
            return 0

        if not args.find or args.replace is None:
            parser.error("--find and --replace are required (or use --undo / --self-test)")
        try:
            pattern = re.compile(args.find)
        except re.error as exc:
            print(f"error: bad --find regex: {exc}", file=sys.stderr)
            return 2

        plan = build_plan(collect_files(root, args.recursive, args.ext),
                          pattern, args.replace, args.start, args.step)
    except PlanError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    problems = check_plan(plan)
    if args.json:
        print(json.dumps({
            "dry_run": not args.apply,
            "renames": [{"from": str(s.relative_to(root)),
                         "to": str(d.relative_to(root))} for s, d in plan],
            "problems": problems,
        }, indent=2))
    else:
        for src, dst in plan:
            print(f"{src.relative_to(root)} -> {dst.relative_to(root)}")

    if problems:
        for problem in problems:
            print(f"conflict: {problem}", file=sys.stderr)
        print("Nothing was renamed.", file=sys.stderr)
        return 1
    if not plan:
        if not args.json:
            print("No files matched; nothing to rename.")
        return 0
    if not args.apply:
        if not args.json:
            print(f"{len(plan)} file(s) would be renamed. "
                  "Re-run with --apply to do it.")
        return 0

    try:
        apply_plan(plan, root)
    except OSError as exc:
        print(f"error: rename failed partway: {exc}", file=sys.stderr)
        return 2
    if not args.json:
        print(f"Renamed {len(plan)} file(s). Undo log: {root / UNDO_NAME}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
