#!/usr/bin/env python3
"""mdlinks - check local links and anchors in Markdown files, offline.

Renaming a heading or moving a file silently breaks every Markdown
link that pointed at it, and nothing complains until a reader clicks
a dead link. mdlinks walks a tree of .md files and checks every
local link and image: the target file must exist, and a #anchor
must match a heading in the target file, using GitHub's heading
slug rules (lowercase, punctuation dropped, spaces become hyphens,
repeated headings get -1, -2, ... suffixes).

    $ mdlinks.py docs/
    docs/guide.md:12: broken link: setup.md#instal (no heading
        'instal' in docs/setup.md)
    Checked 14 file(s), 96 local link(s): 1 broken.

External URLs (http:, https:, mailto:, tel:, ...) are skipped on
purpose: this tool is offline and deterministic, so it is safe in
CI. Links inside fenced code blocks and inline `code` are ignored,
because they are examples, not links. Inline links, images and
reference-style links ([text][id] with an [id]: target definition)
are all understood.

Exit codes: 0 = every local link resolves, 1 = broken links found,
2 = bad arguments or I/O error. Stdlib only, no dependencies.
"""

import argparse
import json
import re
import sys
import tempfile
import urllib.parse
from pathlib import Path

# [text](target), [text](<target with spaces> "title"), ![alt](img)
INLINE_LINK_RE = re.compile(
    r"!?\[[^\]]*\]\(\s*(?:<([^<>]*)>|([^\s()]+))"
    r"(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?\s*\)"
)
# [id]: target  (reference definition, up to 3 leading spaces)
REF_DEF_RE = re.compile(
    r"^ {0,3}\[([^\]]+)\]:\s*(?:<([^<>]*)>|(\S+))", re.MULTILINE
)
# [text][id] and [id][] (full and collapsed reference links)
REF_USE_RE = re.compile(r"!?\[[^\]]*\]\[([^\]]*)\]")
HEADING_RE = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
FENCE_RE = re.compile(r"^ {0,3}(```+|~~~+)")
SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


def slugify(heading):
    """GitHub's anchor slug for one heading's text."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)  # links
    text = re.sub(r"[`*_~]", "", text)  # inline markup
    text = text.strip().lower()
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    return re.sub(r"\s+", "-", text)


def heading_anchors(text):
    """All anchor slugs a Markdown document exposes, in order."""
    anchors = []
    seen = {}
    in_fence = False
    for line in text.splitlines():
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = HEADING_RE.match(line)
        if not match:
            continue
        slug = slugify(match.group(2))
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        anchors.append(slug if count == 0 else f"{slug}-{count}")
    return set(anchors)


def strip_code(text):
    """Blank out fenced blocks and inline code, keeping line numbers."""
    lines = []
    in_fence = False
    for line in text.splitlines():
        if FENCE_RE.match(line):
            in_fence = not in_fence
            lines.append("")
        elif in_fence:
            lines.append("")
        else:
            lines.append(re.sub(r"`[^`]*`", "", line))
    return "\n".join(lines)


def extract_links(text):
    """(line_number, target) for every link/image in a document."""
    cleaned = strip_code(text)
    definitions = {}
    for match in REF_DEF_RE.finditer(cleaned):
        target = match.group(2) or match.group(3)
        definitions[match.group(1).strip().lower()] = target

    found = []
    for match in INLINE_LINK_RE.finditer(cleaned):
        target = match.group(1) or match.group(2)
        line = cleaned.count("\n", 0, match.start()) + 1
        found.append((line, target))
    for match in REF_USE_RE.finditer(cleaned):
        label = match.group(1).strip().lower()
        if not label:  # collapsed [id][]: label is the link text
            label = match.group(0).split("]")[0].lstrip("![").strip().lower()
        if label in definitions:
            line = cleaned.count("\n", 0, match.start()) + 1
            found.append((line, definitions[label]))
    return sorted(found)


def check_file(path, anchor_cache):
    """Broken-link records for one Markdown file."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return [], [{"file": str(path), "line": 0, "target": "",
                     "problem": f"cannot read file: {exc}"}]
    broken = []
    checked = 0
    for line, target in extract_links(text):
        if not target or target == "#" or SCHEME_RE.match(target):
            continue  # external or placeholder: out of scope offline
        checked += 1
        raw_path, _, fragment = target.partition("#")
        raw_path = urllib.parse.unquote(raw_path.split("?")[0])
        fragment = urllib.parse.unquote(fragment).lower()
        dest = path if not raw_path else (path.parent / raw_path)
        if not dest.exists():
            broken.append({"file": str(path), "line": line,
                           "target": target,
                           "problem": f"no such file: {dest}"})
            continue
        if fragment and dest.is_file() and dest.suffix.lower() in (
                ".md", ".markdown"):
            key = str(dest.resolve())
            if key not in anchor_cache:
                anchor_cache[key] = heading_anchors(
                    dest.read_text(encoding="utf-8", errors="replace"))
            if fragment not in anchor_cache[key]:
                broken.append(
                    {"file": str(path), "line": line, "target": target,
                     "problem": f"no heading '{fragment}' in {dest}"})
    return checked, broken


def collect_markdown(roots):
    files = []
    for root in roots:
        if root.is_file():
            files.append(root)
        elif root.is_dir():
            files.extend(sorted(
                p for p in root.rglob("*")
                if p.is_file() and p.suffix.lower() in (".md", ".markdown")
                and ".git" not in p.parts))
        else:
            raise FileNotFoundError(f"no such file or folder: {root}")
    return files


def run(roots, as_json):
    files = collect_markdown(roots)
    anchor_cache = {}
    total_links = 0
    broken = []
    for path in files:
        checked, problems = check_file(path, anchor_cache)
        total_links += checked
        broken.extend(problems)
    if as_json:
        print(json.dumps({"files": len(files), "links": total_links,
                          "broken": broken}, indent=2))
    else:
        for item in broken:
            print(f"{item['file']}:{item['line']}: broken link: "
                  f"{item['target']} ({item['problem']})")
        print(f"Checked {len(files)} file(s), {total_links} local "
              f"link(s): {len(broken)} broken.")
    return 1 if broken else 0


def self_test():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "setup.md").write_text(
            "# Install Guide\n\n## First Steps!\n\n## First Steps\n",
            encoding="utf-8")
        (root / "img.png").write_bytes(b"\x89PNG")
        (root / "index.md").write_text(
            "# Home\n"
            "[ok](setup.md#install-guide)\n"
            "[dup heading](setup.md#first-steps-1)\n"
            "[same file](#home)\n"
            "![pic](img.png)\n"
            "[ref][s]\n"
            "[external](https://example.com/nope)\n"
            "`[in code](missing.md)`\n"
            "```\n[fenced](also-missing.md)\n```\n"
            "[bad anchor](setup.md#nope)\n"
            "[bad file](gone.md)\n"
            "\n[s]: setup.md\n",
            encoding="utf-8")
        files = collect_markdown([root])
        assert len(files) == 2, files
        cache = {}
        checked, broken = check_file(root / "index.md", cache)
        # 7 local links: ok, dup, same-file, image, ref, 2 bad.
        assert checked == 7, checked
        assert len(broken) == 2, broken
        targets = {b["target"] for b in broken}
        assert targets == {"setup.md#nope", "gone.md"}, targets
        assert slugify("Hello, World! (v2)") == "hello-world-v2"
    print("All markdown link checks passed.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Check local links and #anchors in Markdown "
                    "files (offline; external URLs are skipped).")
    parser.add_argument("paths", nargs="*", default=["."],
                        help="Markdown files or folders (default: .)")
    parser.add_argument("--json", action="store_true",
                        help="machine-readable report")
    parser.add_argument("--self-test", action="store_true",
                        help="run the built-in checks and exit")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    try:
        return run([Path(p) for p in args.paths], args.json)
    except FileNotFoundError as exc:
        print(f"mdlinks: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
