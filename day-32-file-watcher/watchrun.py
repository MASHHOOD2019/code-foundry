#!/usr/bin/env python3
"""watchrun - run a command whenever files change.

A small `entr`-style watcher: poll a list of files and directories,
and run a command every time something is created, modified, or
deleted. Useful for re-running tests on save, rebuilding a site
when sources change, or restarting a dev server.

    watchrun.py src tests -- python -m pytest -q
    watchrun.py src --debounce 1.0 -- npm run build
    watchrun.py main.py --once -- echo changed

Changes are detected by comparing file size and mtime, then
confirmed by hashing the file, so a bare `touch` (same content,
new mtime) does not trigger a run. Rapid bursts of saves are
collapsed into one run after the debounce window goes quiet.
Directories are watched recursively; `.git`, `__pycache__`,
`.venv` and `node_modules` are skipped by default, and extra
patterns can be added with `--exclude` (fnmatch, repeatable).

Exit codes: 0 = stopped cleanly (--once fired, --timeout
elapsed, or Ctrl-C), 1 = bad usage, 2 = a watched path does
not exist or the command failed to start. The command's own
exit code is reported but does not stop the watcher.
Stdlib only, no dependencies.
"""

import argparse
import fnmatch
import hashlib
import os
import shlex
import signal
import subprocess
import sys
import time
from pathlib import Path

# Author: Mashhood Ali

CHUNK_SIZE = 1024 * 1024  # 1 MiB reads

DEFAULT_EXCLUDES = (
    ".git/*",
    "*/.git/*",
    "__pycache__/*",
    "*/__pycache__/*",
    ".venv/*",
    "*/.venv/*",
    "node_modules/*",
    "*/node_modules/*",
    "*.pyc",
)


class WatchError(Exception):
    """A usage or setup problem (exit code 1 or 2)."""


def is_excluded(relative_posix, patterns):
    """True if the relative path matches any fnmatch exclude pattern."""
    name = Path(relative_posix).name
    return any(
        fnmatch.fnmatch(relative_posix, pattern)
        or fnmatch.fnmatch(name, pattern)
        for pattern in patterns
    )


def hash_file(path):
    """SHA-256 of a file, streamed in chunks. None if it cannot be read."""
    try:
        digest = hashlib.sha256()
        with open(path, "rb") as handle:
            while True:
                chunk = handle.read(CHUNK_SIZE)
                if not chunk:
                    break
                digest.update(chunk)
        return digest.hexdigest()
    except OSError:
        return None


def collect_files(paths, excludes):
    """Expand watched paths into {relative display path: absolute Path}.

    Files are listed as given; directories are walked recursively.
    The display key is the path as typed for a single file, or the
    path relative to its watched directory for files found inside one.
    """
    files = {}
    for raw in paths:
        root = Path(raw)
        if root.is_file():
            if not is_excluded(root.name, excludes):
                files[str(root)] = root
        elif root.is_dir():
            for dirpath, dirnames, filenames in os.walk(root):
                dirnames.sort()
                # Prune excluded directories so we never descend into them.
                dirnames[:] = [
                    d
                    for d in dirnames
                    if not is_excluded(
                        (Path(dirpath) / d).relative_to(root).as_posix()
                        + "/*",
                        excludes,
                    )
                ]
                for name in sorted(filenames):
                    full = Path(dirpath) / name
                    rel = full.relative_to(root).as_posix()
                    if is_excluded(rel, excludes):
                        continue
                    files[str(root / rel)] = full
        else:
            raise WatchError(f"watched path does not exist: {raw}")
    return files


def snapshot(files):
    """Map display path -> (size, mtime_ns, sha256) for every file.

    Unreadable files keep their size/mtime with a None hash, so a
    permission change still registers as a change.
    """
    state = {}
    for display, path in files.items():
        try:
            info = path.stat()
        except OSError:
            state[display] = None  # vanished between listing and stat
            continue
        state[display] = (info.st_size, info.st_mtime_ns, hash_file(path))
    return state


def diff_states(old, new):
    """Return (added, modified, removed) display paths between snapshots.

    A file counts as modified only when its size or content hash
    changed; a bare `touch` (new mtime, same content) is ignored.
    """
    added = sorted(p for p in new if p not in old)
    removed = sorted(p for p in old if p not in new)
    modified = sorted(
        p
        for p in new
        if p in old and old[p] is not None and new[p] is not None
        and (old[p][0], old[p][2]) != (new[p][0], new[p][2])
    )
    return added, modified, removed


def describe_changes(added, modified, removed):
    """One human-readable line per changed path, grouped by kind."""
    lines = []
    for path in added:
        lines.append(f"  added     {path}")
    for path in modified:
        lines.append(f"  modified  {path}")
    for path in removed:
        lines.append(f"  removed   {path}")
    return lines


def run_command(command, clear, quiet):
    """Run the command, print its exit code, return it."""
    if clear:
        os.system("clear" if os.name == "posix" else "cls")
    command_text = shlex.join(command)
    if not quiet:
        stamp = time.strftime("%H:%M:%S")
        print(f"[{stamp}] running: {command_text}")
    try:
        result = subprocess.run(command_text, shell=True)
    except OSError as exc:
        print(f"watchrun: cannot start command: {exc}", file=sys.stderr)
        return 2
    if not quiet:
        print(f"[{time.strftime('%H:%M:%S')}] command exited {result.returncode}")
    return result.returncode


def watch(args):
    excludes = list(DEFAULT_EXCLUDES) + list(args.exclude or [])
    files = collect_files(args.paths, excludes)
    if not files:
        raise WatchError("nothing to watch: no files matched the given paths")

    command = args.command
    if not command:
        raise WatchError("no command given after '--' (e.g. -- make test)")

    stop = {"requested": False}

    def _on_signal(signum, frame):
        stop["requested"] = True

    signal.signal(signal.SIGINT, _on_signal)
    signal.signal(signal.SIGTERM, _on_signal)

    state = snapshot(files)
    if not args.quiet:
        print(
            f"watching {len(state)} file(s) in "
            + ", ".join(str(p) for p in args.paths)
            + f" (poll {args.interval}s, debounce {args.debounce}s)"
        )
        print("press Ctrl-C to stop")

    started = time.monotonic()
    pending_since = None
    pending_changes = None

    while not stop["requested"]:
        if args.timeout is not None and time.monotonic() - started >= args.timeout:
            if not args.quiet:
                print(f"timeout of {args.timeout}s reached, stopping")
            return 0

        time.sleep(args.interval)

        # Re-scan: new files can appear, watched files can be deleted.
        files = collect_files(args.paths, excludes)
        new_state = snapshot(files)
        added, modified, removed = diff_states(state, new_state)
        state = new_state

        if added or modified or removed:
            now = time.monotonic()
            if pending_since is None:
                pending_since = now
                pending_changes = (added, modified, removed)
            else:
                # Merge into the pending batch; the debounce clock
                # restarts so a burst of saves fires once.
                pending_since = now
                old_a, old_m, old_r = pending_changes
                pending_changes = (
                    sorted(set(old_a) | set(added)),
                    sorted(set(old_m) | set(modified)),
                    sorted(set(old_r) | set(removed)),
                )
            if not args.quiet:
                for line in describe_changes(added, modified, removed):
                    print(f"[{time.strftime('%H:%M:%S')}] change:{line}")
        elif pending_since is not None:
            if time.monotonic() - pending_since >= args.debounce:
                added, modified, removed = pending_changes
                pending_since = None
                pending_changes = None
                run_command(command, args.clear, args.quiet)
                if args.once:
                    return 0
                # Rescan after the command: it may have rewritten files.
                state = snapshot(collect_files(args.paths, excludes))

    if not args.quiet:
        print("stopped")
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="watchrun",
        description="Run a command whenever watched files change.",
        epilog="Example: watchrun.py src tests -- python -m pytest -q",
    )
    parser.add_argument(
        "paths", nargs="+", help="file(s) or director(ies) to watch"
    )
    parser.add_argument(
        "--interval", type=float, default=0.5,
        help="seconds between scans (default: 0.5)",
    )
    parser.add_argument(
        "--debounce", type=float, default=0.5,
        help="seconds of quiet after the last change before "
             "running (default: 0.5)",
    )
    parser.add_argument(
        "--exclude", action="append", metavar="PATTERN",
        help="fnmatch pattern to skip; repeatable "
             "(e.g. --exclude '*.log')",
    )
    parser.add_argument(
        "--once", action="store_true",
        help="run once on the first change, then exit",
    )
    parser.add_argument(
        "--clear", action="store_true",
        help="clear the screen before each run",
    )
    parser.add_argument(
        "-q", "--quiet", action="store_true",
        help="only run the command, print nothing about changes",
    )
    parser.add_argument(
        "--timeout", type=float, default=None, metavar="SECONDS",
        help="stop after this many seconds even with no changes",
    )
    return parser


def main(argv=None):
    parser = build_parser()
    # Line-buffer stdout so watchers' progress shows live when redirected.
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except (AttributeError, ValueError):
        pass
    argv = list(sys.argv[1:] if argv is None else argv)
    # Split the command off at the first '--' ourselves: argparse's
    # REMAINDER would swallow options that come after the paths.
    if "--" in argv:
        split = argv.index("--")
        left, command = argv[:split], argv[split + 1:]
    else:
        left, command = argv, []
    args = parser.parse_args(left)
    args.command = command
    if args.interval <= 0:
        parser.error("--interval must be positive")
    if args.debounce < 0:
        parser.error("--debounce must not be negative")
    if args.timeout is not None and args.timeout <= 0:
        parser.error("--timeout must be positive")
    try:
        return watch(args)
    except WatchError as exc:
        print(f"watchrun: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
