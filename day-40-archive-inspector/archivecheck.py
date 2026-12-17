#!/usr/bin/env python3
"""archivecheck - inspect a zip/tar archive before you extract it.

Extracting an archive you did not make is trusting every path inside
it. A crafted entry like ``../../etc/cron.d/evil`` (a "zip slip"), an
absolute path, or a symlink pointing outside the target folder can
write files anywhere the extractor can reach, and a small archive
can expand to gigabytes (a zip bomb). archivecheck reads only the
archive's directory, never extracts anything, and reports:

    $ archivecheck.py release.zip
    release.zip (zip, 1.2 MB on disk)
      entries        42 (38 files, 4 directories)
      uncompressed   5.6 MB
      ratio          4.7x
      largest        bin/app (2.1 MB)
      verdict        SAFE

    $ archivecheck.py sketchy.tar.gz
    sketchy.tar.gz (tar.gz, 3.1 KB on disk)
      entries        3 (2 files, 1 symlink)
      uncompressed   12 B
      ratio          0.0x
      verdict        UNSAFE
        ! path traversal: ../../tmp/evil
        ! symlink escapes archive: link -> /etc/passwd

Checks: ``..`` path components and absolute or drive-letter paths,
symlink/hardlink targets that resolve outside the archive root,
duplicate entry names (later entries silently overwrite earlier
ones), encrypted zip entries, and expansion ratios above 100x on
entries larger than 10 MB. Tar variants (.tar, .tar.gz, .tar.bz2,
.tar.xz) and zip are detected from file content, not the extension.

Exit codes: 0 = every archive safe, 1 = an unsafe entry was found,
2 = unreadable file or bad arguments. Stdlib only, no dependencies.
"""

import argparse
import json
import posixpath
import sys
import tarfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

BOMB_RATIO = 100.0
BOMB_MIN_SIZE = 10 * 1024 * 1024  # only flag big entries; tiny text
# files compress past 100x legitimately and are not a disk risk.


@dataclass
class Entry:
    name: str
    size: int
    compressed: int | None  # None when the format hides it (tar)
    kind: str  # file, directory, symlink, hardlink, other
    link_target: str | None = None
    encrypted: bool = False


@dataclass
class Report:
    path: str
    format: str
    disk_size: int
    entries: list[Entry] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)

    @property
    def uncompressed(self) -> int:
        return sum(e.size for e in self.entries if e.kind == "file")

    @property
    def ratio(self) -> float:
        return self.uncompressed / self.disk_size if self.disk_size else 0.0

    @property
    def safe(self) -> bool:
        return not self.issues


def human(n: int) -> str:
    value = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"  # unreachable, keeps type checkers quiet


def path_issue(name: str) -> str | None:
    """Return why an entry name is unsafe to extract, or None."""
    unified = name.replace("\\", "/")
    if unified.startswith("/"):
        return f"absolute path: {name}"
    if len(unified) >= 2 and unified[1] == ":" and unified[0].isalpha():
        return f"drive-letter path: {name}"
    if ".." in unified.split("/"):
        return f"path traversal: {name}"
    return None


def link_issue(entry: Entry) -> str | None:
    """A link is unsafe when its target resolves outside the root."""
    target = (entry.link_target or "").replace("\\", "/")
    if not target:
        return f"{entry.kind} with no target: {entry.name}"
    if target.startswith("/") or (len(target) >= 2 and target[1] == ":"):
        return f"{entry.kind} escapes archive: {entry.name} -> {entry.link_target}"
    base = posixpath.dirname(entry.name.replace("\\", "/"))
    resolved = posixpath.normpath(posixpath.join(base, target))
    if resolved == ".." or resolved.startswith("../"):
        return f"{entry.kind} escapes archive: {entry.name} -> {entry.link_target}"
    return None


def audit(report: Report) -> None:
    seen: dict[str, int] = {}
    for entry in report.entries:
        seen[entry.name] = seen.get(entry.name, 0) + 1
        issue = path_issue(entry.name)
        if issue:
            report.issues.append(issue)
        if entry.kind in ("symlink", "hardlink"):
            issue = link_issue(entry)
            if issue:
                report.issues.append(issue)
        if entry.encrypted:
            report.issues.append(f"encrypted entry (cannot inspect): {entry.name}")
        if (
            entry.compressed
            and entry.size > BOMB_MIN_SIZE
            and entry.size / entry.compressed > BOMB_RATIO
        ):
            report.issues.append(
                f"suspicious expansion {entry.size / entry.compressed:.0f}x: "
                f"{entry.name} ({human(entry.compressed)} -> {human(entry.size)})"
            )
    for name, count in sorted(seen.items()):
        if count > 1:
            report.issues.append(f"duplicate entry x{count} (overwrites on extract): {name}")
    if report.uncompressed > BOMB_MIN_SIZE and report.ratio > BOMB_RATIO:
        report.issues.append(
            f"suspicious overall expansion {report.ratio:.0f}x: "
            f"{human(report.disk_size)} -> {human(report.uncompressed)}"
        )


def read_zip(path: Path) -> Report:
    report = Report(str(path), "zip", path.stat().st_size)
    with zipfile.ZipFile(path) as zf:
        for info in zf.infolist():
            mode = info.external_attr >> 16
            if info.is_dir():
                kind = "directory"
            elif mode and (mode & 0o170000) == 0o120000:
                kind = "symlink"
            else:
                kind = "file"
            target = None
            if kind == "symlink" and info.file_size <= 4096:
                # A zip symlink stores its target as the file body.
                try:
                    target = zf.read(info).decode("utf-8", "replace")
                except (RuntimeError, zipfile.BadZipFile):
                    target = None
            report.entries.append(
                Entry(
                    name=info.filename,
                    size=info.file_size,
                    compressed=info.compress_size,
                    kind=kind,
                    link_target=target,
                    encrypted=bool(info.flag_bits & 0x1),
                )
            )
    return report


def read_tar(path: Path) -> Report:
    suffixes = "".join(path.suffixes).lower()
    fmt = next(
        (f"tar{s}" for s in (".gz", ".bz2", ".xz") if suffixes.endswith(f".tar{s}")),
        "tar",
    )
    report = Report(str(path), fmt, path.stat().st_size)
    with tarfile.open(path, "r:*") as tf:
        for member in tf.getmembers():
            if member.isdir():
                kind = "directory"
            elif member.issym():
                kind = "symlink"
            elif member.islnk():
                kind = "hardlink"
            elif member.isfile():
                kind = "file"
            else:
                kind = "other"
            report.entries.append(
                Entry(
                    name=member.name,
                    size=member.size if kind == "file" else 0,
                    compressed=None,
                    kind=kind,
                    link_target=member.linkname or None,
                )
            )
    return report


def inspect(path: Path) -> Report:
    if zipfile.is_zipfile(path):
        report = read_zip(path)
    elif tarfile.is_tarfile(path):
        report = read_tar(path)
    else:
        raise ValueError("not a zip or tar archive (checked file content)")
    audit(report)
    return report


def render(report: Report, top: int) -> str:
    counts: dict[str, int] = {}
    for entry in report.entries:
        counts[entry.kind] = counts.get(entry.kind, 0) + 1
    breakdown = ", ".join(
        f"{n} {kind}{'s' if n != 1 else ''}" for kind, n in sorted(counts.items())
    )
    lines = [
        f"{report.path} ({report.format}, {human(report.disk_size)} on disk)",
        f"  entries        {len(report.entries)} ({breakdown or 'empty'})",
        f"  uncompressed   {human(report.uncompressed)}",
        f"  ratio          {report.ratio:.1f}x",
    ]
    largest = sorted(
        (e for e in report.entries if e.kind == "file"),
        key=lambda e: e.size,
        reverse=True,
    )[:top]
    for i, entry in enumerate(largest):
        label = "largest" if i == 0 else ""
        lines.append(f"  {label:<14} {entry.name} ({human(entry.size)})")
    lines.append(f"  verdict        {'SAFE' if report.safe else 'UNSAFE'}")
    lines.extend(f"    ! {issue}" for issue in report.issues)
    return "\n".join(lines)


def as_json(report: Report) -> dict:
    return {
        "path": report.path,
        "format": report.format,
        "disk_size": report.disk_size,
        "entries": len(report.entries),
        "uncompressed": report.uncompressed,
        "ratio": round(report.ratio, 2),
        "safe": report.safe,
        "issues": report.issues,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="archivecheck",
        description="Inspect zip/tar archives for unsafe paths, escaping "
        "links, duplicates and zip-bomb expansion before extracting.",
    )
    parser.add_argument("archives", nargs="+", help="zip or tar archive(s) to inspect")
    parser.add_argument("--top", type=int, default=1, metavar="N",
                        help="show the N largest files (default 1)")
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    args = parser.parse_args(argv)
    if args.top < 0:
        parser.error("--top must be 0 or more")

    reports: list[Report] = []
    failed = False
    for name in args.archives:
        path = Path(name)
        try:
            reports.append(inspect(path))
        except (OSError, ValueError, tarfile.TarError, zipfile.BadZipFile) as exc:
            print(f"archivecheck: {name}: {exc}", file=sys.stderr)
            failed = True

    if args.json:
        print(json.dumps([as_json(r) for r in reports], indent=2))
    else:
        print("\n\n".join(render(r, args.top) for r in reports))
    if failed:
        return 2
    return 0 if all(r.safe for r in reports) else 1


if __name__ == "__main__":
    sys.exit(main())
