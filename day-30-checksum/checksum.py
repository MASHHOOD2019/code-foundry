#!/usr/bin/env python3
"""checksum - file integrity manifests for a directory tree.

Creates a SHA-256 manifest of every file under a directory, then
verifies the tree against it later: catch a file that changed,
went missing, or appeared out of nowhere after a backup, a
download, or a deploy.

    python3 checksum.py create ~/project -o checksums.sha256
    python3 checksum.py verify -m checksums.sha256
    python3 checksum.py verify -m checksums.sha256 --root ~/project

The manifest is plain `sha256sum` format, one line per file:

    <hex digest><two spaces><relative/path>

so GNU `sha256sum -c checksums.sha256` works on it too. The
algorithm is detected from the digest length on verify, so
sha256 (64 hex chars), sha512 (128) and md5 (32) manifests all
verify without extra flags. Files are hashed in parallel with a
thread pool and read in 1 MiB chunks, so multi-gigabyte trees
stay fast without loading anything whole into memory.

Exit codes: 0 = everything matches, 1 = a file failed, is
missing, or is new, 2 = bad usage or an unreadable manifest.
Stdlib only, no dependencies.
"""

import argparse
import concurrent.futures
import fnmatch
import hashlib
import os
import sys
from pathlib import Path

# Author: Mashhood Ali

CHUNK_SIZE = 1024 * 1024  # 1 MiB reads

ALGORITHMS = {
    "sha256": (hashlib.sha256, 64),
    "sha512": (hashlib.sha512, 128),
    "md5": (hashlib.md5, 32),
}

# Reverse lookup: digest length -> algorithm name.
BY_DIGEST_LENGTH = {length: name for name, (_, length) in ALGORITHMS.items()}


class ChecksumError(Exception):
    """A usage or manifest problem (exit code 2)."""


def hash_file(path, algorithm):
    """Hash one file, streaming it in chunks. Returns the hex digest."""
    constructor, _ = ALGORITHMS[algorithm]
    digest = constructor()
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(CHUNK_SIZE)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def is_excluded(relative_posix, patterns):
    """True if the relative path matches any fnmatch exclude pattern."""
    return any(
        fnmatch.fnmatch(relative_posix, pattern)
        or fnmatch.fnmatch(Path(relative_posix).name, pattern)
        for pattern in patterns
    )


def collect_files(root, excludes, follow_symlinks):
    """Walk root and return sorted relative POSIX paths of regular files.

    Symlinks are skipped unless follow_symlinks is set, in which case
    only links pointing at regular files are followed. Broken links
    are reported and skipped, never followed into a loop.
    """
    found = []
    skipped_links = 0
    for dirpath, dirnames, filenames in os.walk(root, followlinks=follow_symlinks):
        dirnames.sort()
        for name in sorted(filenames):
            full = Path(dirpath) / name
            rel = full.relative_to(root).as_posix()
            if is_excluded(rel, excludes):
                continue
            if full.is_symlink() and not follow_symlinks:
                skipped_links += 1
                continue
            if not full.is_file():
                skipped_links += 1
                continue
            found.append(rel)
    return found, skipped_links


def hash_many(root, relative_paths, algorithm, workers):
    """Hash every path in parallel. Returns (results, failures).

    results maps relative path -> hex digest; failures maps
    relative path -> the error message, so one unreadable file
    does not abort the whole run.
    """
    results = {}
    failures = {}

    def _hash_one(rel):
        return rel, hash_file(root / rel, algorithm)

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_hash_one, rel): rel for rel in relative_paths}
        for future in concurrent.futures.as_completed(futures):
            rel = futures[future]
            try:
                _, digest = future.result()
            except OSError as exc:
                failures[rel] = str(exc)
            else:
                results[rel] = digest
    return results, failures


def parse_manifest_line(line, lineno):
    """Parse one `hash  path` line. Returns (digest, path) or None.

    Blank lines and `#` comments are skipped. Both the text form
    (`hash  path`) and the binary form (`hash *path`) are accepted.
    """
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return None
    parts = stripped.split(None, 1)
    if len(parts) != 2:
        raise ChecksumError(f"line {lineno}: not a '<hash> <path>' line: {line!r}")
    digest, path = parts
    if not all(ch in "0123456789abcdefABCDEF" for ch in digest):
        raise ChecksumError(f"line {lineno}: digest is not hex: {digest!r}")
    return digest.lower(), path[1:] if path.startswith("*") else path


def load_manifest(manifest_path):
    """Read a manifest file. Returns a list of (digest, path) entries."""
    try:
        text = manifest_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ChecksumError(f"cannot read manifest {manifest_path}: {exc}")
    entries = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        parsed = parse_manifest_line(line, lineno)
        if parsed is not None:
            entries.append(parsed)
    if not entries:
        raise ChecksumError(f"manifest {manifest_path} has no entries")
    return entries


def detect_algorithm(entries):
    """Infer the hash algorithm from the digest length in the manifest."""
    lengths = {len(digest) for digest, _ in entries}
    if len(lengths) != 1:
        raise ChecksumError(
            "manifest mixes digest lengths "
            f"({sorted(lengths)}); one algorithm per manifest"
        )
    (length,) = lengths
    algorithm = BY_DIGEST_LENGTH.get(length)
    if algorithm is None:
        raise ChecksumError(
            f"digest length {length} is not sha256, sha512 or md5"
        )
    return algorithm


def cmd_create(args):
    root = Path(args.directory).resolve()
    if not root.is_dir():
        raise ChecksumError(f"{root} is not a directory")

    output = Path(args.output)
    excludes = list(args.exclude or [])
    if output.is_absolute():
        try:
            output_rel = output.relative_to(root).as_posix()
        except ValueError:
            output_rel = None
    else:
        output_rel = output.as_posix()
    if output_rel is not None:
        # Never hash the manifest into itself.
        excludes.append(output_rel)

    relative_paths, skipped_links = collect_files(
        root, excludes, follow_symlinks=args.follow_symlinks
    )
    if not relative_paths:
        print(f"no files found under {root}", file=sys.stderr)
        return 1

    workers = args.workers or min(32, (os.cpu_count() or 1) + 4)
    results, failures = hash_many(root, relative_paths, args.algorithm, workers)

    try:
        with open(output, "w", encoding="utf-8", newline="\n") as handle:
            for rel in sorted(results):
                handle.write(f"{results[rel]}  {rel}\n")
    except OSError as exc:
        raise ChecksumError(f"cannot write manifest {output}: {exc}")

    total_bytes = sum((root / rel).stat().st_size for rel in results)
    print(
        f"wrote {len(results)} entr{'y' if len(results) == 1 else 'ies'} "
        f"({total_bytes} bytes, {args.algorithm}) to {output}"
    )
    if skipped_links:
        print(f"skipped {skipped_links} symlink(s)/special file(s)")
    for rel, error in sorted(failures.items()):
        print(f"error: {rel}: {error}", file=sys.stderr)
    if failures:
        print(
            f"{len(failures)} file(s) could not be hashed; "
            "they are missing from the manifest",
            file=sys.stderr,
        )
        return 1
    return 0


def cmd_verify(args):
    manifest_path = Path(args.manifest)
    entries = load_manifest(manifest_path)
    algorithm = detect_algorithm(entries)

    root = Path(args.root).resolve() if args.root else manifest_path.parent.resolve()
    if not root.is_dir():
        raise ChecksumError(f"{root} is not a directory")

    manifest_rel = None
    try:
        manifest_rel = manifest_path.resolve().relative_to(root).as_posix()
    except ValueError:
        pass

    paths = [path for _, path in entries]
    results, failures = hash_many(root, paths, algorithm, args.workers or 8)

    ok = failed = missing = 0
    for digest, rel in entries:
        if rel in failures:
            missing += 1
            print(f"MISSING  {rel} ({failures[rel]})")
        elif results.get(rel) != digest:
            failed += 1
            print(f"FAILED   {rel}")
        else:
            ok += 1
            if not args.quiet:
                print(f"OK       {rel}")

    new_files = []
    if args.root:
        on_disk, _ = collect_files(root, [], follow_symlinks=False)
        known = {path for _, path in entries}
        new_files = sorted(p for p in on_disk if p not in known and p != manifest_rel)
        for rel in new_files:
            print(f"NEW      {rel} (on disk, not in manifest)")

    checked = len(entries)
    print(
        f"{checked} checked, {ok + failed} hashed: {ok} OK, "
        f"{failed} failed, {missing} missing, {len(new_files)} new"
    )
    return 0 if failed == 0 and missing == 0 and not new_files else 1


def build_parser():
    parser = argparse.ArgumentParser(
        prog="checksum",
        description="Create and verify SHA-256 file integrity manifests.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    create = sub.add_parser(
        "create", help="hash a directory tree into a manifest file"
    )
    create.add_argument("directory", help="directory to hash")
    create.add_argument("-o", "--output", default="checksums.sha256",
                        help="manifest file to write (default: checksums.sha256)")
    create.add_argument("--algorithm", choices=sorted(ALGORITHMS),
                        default="sha256", help="hash algorithm (default: sha256)")
    create.add_argument("--exclude", action="append", metavar="PATTERN",
                        help="fnmatch pattern to skip; repeatable "
                             "(e.g. --exclude '*.log' --exclude '.git/*')")
    create.add_argument("--follow-symlinks", action="store_true",
                        help="follow symlinks instead of skipping them")
    create.add_argument("--workers", type=int, default=None,
                        help="hashing threads (default: CPU count + 4, capped at 32)")
    create.set_defaults(func=cmd_create)

    verify = sub.add_parser(
        "verify", help="check a directory tree against a manifest file"
    )
    verify.add_argument("-m", "--manifest", required=True,
                        help="manifest file to verify against")
    verify.add_argument("--root", default=None,
                        help="directory the manifest describes "
                             "(default: the manifest's own folder); "
                             "also reports files on disk but not in the manifest")
    verify.add_argument("--workers", type=int, default=None,
                        help="hashing threads (default: 8)")
    verify.add_argument("-q", "--quiet", action="store_true",
                        help="only print failures, missing and new files")
    verify.set_defaults(func=cmd_verify)

    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except ChecksumError as exc:
        print(f"checksum: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
