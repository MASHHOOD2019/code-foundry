#!/usr/bin/env python3
"""envlint - lint .env files before they break a deploy.

Catches the mistakes that only surface at runtime: a duplicate key
shadowing the value you meant, a typo in a key name, an unclosed
quote swallowing the next ten lines, a ${VAR} pointing at nothing,
or a key your .env.example promises that your .env never defines.

    python3 envlint.py .env
    python3 envlint.py .env --example .env.example --strict
    python3 envlint.py app.env worker.env --json report.json

Parsing follows the common dotenv rules: `export KEY=VALUE` is
accepted, keys are [A-Za-z_][A-Za-z0-9_]*, values may be unquoted,
single-quoted (literal) or double-quoted (with \\n, \\t, \\", \\\\,
\\$ escapes), and double-quoted values may span lines. In unquoted
values a `#` preceded by whitespace starts a comment; a `#` with
no space before it is part of the value.

Findings are errors or warnings, each with a code, file and line:

  E001  line has no '=' (a bare KEY on its own line)
  E002  invalid key name
  E003  duplicate key (the later value wins at load time)
  E004  unclosed quote (the value runs to end of file)
  E005  key in --example is missing from the .env file
  W001  empty value (KEY= with nothing after it)
  W002  unquoted value contains whitespace (probably meant quotes)
  W003  lowercase key (convention is UPPER_SNAKE_CASE)
  W004  ${VAR} or $VAR refers to a variable defined nowhere:
        not in this file, not in an earlier file, not in the
        environment
  W005  placeholder value such as changeme, TODO, xxx or
        your-api-key-here (a secret that was never filled in)
  W006  key present in .env but not in --example
  W007  value contains a literal newline escape in single quotes
        (single-quoted values are literal; \\n stays two characters)

Exit code is 1 when any error is found, 0 otherwise; --strict
also fails on warnings, so it slots straight into CI. Stdlib only.
"""

# Author: Mashhood Ali

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field

KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
INTERPOLATION_RE = re.compile(r"\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))")
PLACEHOLDER_RE = re.compile(
    r"^(changeme|change-me|todo|xxx+|your[-_ ]?(api[-_ ]?)?key[-_ ]?here|"
    r"replace[-_ ]?me|insert[-_ ]?key[-_ ]?here|secret|password|123456)$",
    re.IGNORECASE,
)
DOUBLE_QUOTE_ESCAPES = {
    "n": "\n",
    "t": "\t",
    "r": "\r",
    '"': '"',
    "\\": "\\",
    "$": "$",
}


@dataclass
class Finding:
    """One lint result, tied to a file and a line number."""

    code: str
    severity: str  # "error" or "warning"
    path: str
    line: int
    message: str

    def text(self) -> str:
        location = f"{self.path}:{self.line}" if self.line else self.path
        return f"{location}: {self.severity}: {self.code}: {self.message}"


@dataclass
class Entry:
    """One parsed KEY=VALUE pair, with where it came from."""

    key: str
    value: str
    line: int
    quoted: str  # "none", "single" or "double"


@dataclass
class ParsedFile:
    path: str
    entries: list[Entry] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)


def _read_lines(path: str) -> list[str]:
    """Read a file as text, tolerating a BOM and CRLF line endings."""
    with open(path, "r", encoding="utf-8-sig", errors="strict") as handle:
        return handle.read().splitlines()


def _parse_double_quoted(lines: list[str], start: int, rest: str) -> tuple[str, int, bool]:
    """Parse a double-quoted value starting at `rest` on line `start`.

    Returns (value, last_line_index, closed). Escape sequences are
    expanded; an unclosed quote consumes lines until one closes it.
    """
    chars: list[str] = []
    i = start
    text = rest
    while True:
        j = 0
        while j < len(text):
            char = text[j]
            if char == "\\" and j + 1 < len(text):
                nxt = text[j + 1]
                chars.append(DOUBLE_QUOTE_ESCAPES.get(nxt, nxt))
                j += 2
            elif char == '"':
                return "".join(chars), i, True
            else:
                chars.append(char)
                j += 1
        i += 1
        if i >= len(lines):
            return "".join(chars), i - 1, False
        chars.append("\n")
        text = lines[i]


def _parse_single_quoted(lines: list[str], start: int, rest: str) -> tuple[str, int, bool]:
    """Parse a single-quoted (literal) value; may span lines."""
    i = start
    text = rest
    while True:
        end = text.find("'")
        if end != -1:
            return text[:end], i, True
        i += 1
        if i >= len(lines):
            return text, i - 1, False
        text = text + "\n" + lines[i]


def _strip_inline_comment(value: str) -> str:
    """Cut an unquoted value at a '#' preceded by whitespace."""
    match = re.search(r"\s#", value)
    return value[: match.start()].rstrip() if match else value.rstrip()


def parse_file(path: str) -> ParsedFile:
    """Parse one .env file, collecting entries and syntax findings."""
    parsed = ParsedFile(path=path)
    try:
        lines = _read_lines(path)
    except OSError as exc:
        parsed.findings.append(
            Finding("E000", "error", path, 0, f"cannot read file: {exc.strerror or exc}")
        )
        return parsed
    except UnicodeDecodeError:
        parsed.findings.append(
            Finding("E000", "error", path, 0, "not valid UTF-8")
        )
        return parsed

    seen: dict[str, int] = {}
    i = 0
    while i < len(lines):
        lineno = i + 1
        raw = lines[i]
        stripped = raw.strip()
        i += 1
        if not stripped or stripped.startswith("#"):
            continue

        body = stripped
        if body.startswith("export "):
            body = body[len("export "):].lstrip()

        if "=" not in body:
            parsed.findings.append(
                Finding("E001", "error", path, lineno,
                        f"no '=' on this line: {stripped!r}")
            )
            continue

        key, _, rest = body.partition("=")
        key = key.strip()
        rest = rest.lstrip()
        if not KEY_RE.match(key):
            parsed.findings.append(
                Finding("E002", "error", path, lineno,
                        f"invalid key name {key!r}; keys must match [A-Za-z_][A-Za-z0-9_]*")
            )
            continue

        if key in seen:
            parsed.findings.append(
                Finding("E003", "error", path, lineno,
                        f"duplicate key {key!r}; first defined on line {seen[key]}, "
                        "the later value wins at load time")
            )
        else:
            seen[key] = lineno

        if key != key.upper():
            parsed.findings.append(
                Finding("W003", "warning", path, lineno,
                        f"lowercase key {key!r}; convention is UPPER_SNAKE_CASE")
            )

        if rest.startswith('"'):
            value, end_line, closed = _parse_double_quoted(lines, i - 1, rest[1:])
            i = end_line + 1
            if not closed:
                parsed.findings.append(
                    Finding("E004", "error", path, lineno,
                            f"unclosed double quote for {key!r}; value runs to end of file")
                )
            parsed.entries.append(Entry(key, value, lineno, "double"))
        elif rest.startswith("'"):
            value, end_line, closed = _parse_single_quoted(lines, i - 1, rest[1:])
            i = end_line + 1
            if not closed:
                parsed.findings.append(
                    Finding("E004", "error", path, lineno,
                            f"unclosed single quote for {key!r}; value runs to end of file")
                )
            if "\\n" in value or "\\t" in value:
                parsed.findings.append(
                    Finding("W007", "warning", path, lineno,
                            f"single-quoted value for {key!r} contains a literal "
                            "\\n or \\t; escapes are not expanded in single quotes")
                )
            parsed.entries.append(Entry(key, value, lineno, "single"))
        else:
            value = _strip_inline_comment(rest)
            if not value:
                parsed.findings.append(
                    Finding("W001", "warning", path, lineno,
                            f"empty value for {key!r}")
                )
            elif any(ch.isspace() for ch in value):
                parsed.findings.append(
                    Finding("W002", "warning", path, lineno,
                            f"unquoted value for {key!r} contains whitespace; "
                            "quote it if the spaces are part of the value")
                )
            parsed.entries.append(Entry(key, value, lineno, "none"))

    return parsed


def lint_interpolations(parsed_files: list[ParsedFile]) -> list[Finding]:
    """Flag ${VAR} references that resolve to nothing.

    A reference counts as defined when the variable appears in an
    earlier file, earlier in the same file, or in the environment.
    Self-references and forward references are flagged, because at
    load time the value is not there yet.
    """
    findings: list[Finding] = []
    defined: set[str] = set(os.environ)
    for parsed in parsed_files:
        for entry in parsed.entries:
            for match in INTERPOLATION_RE.finditer(entry.value):
                name = match.group(1) or match.group(2)
                if name not in defined:
                    findings.append(
                        Finding("W004", "warning", parsed.path, entry.line,
                                f"{entry.key!r} references ${{{name}}} which is "
                                "not defined in this file, an earlier file, or "
                                "the environment")
                    )
            defined.add(entry.key)
    return findings


def lint_placeholders(parsed_files: list[ParsedFile]) -> list[Finding]:
    """Flag values that are still the template placeholder."""
    findings: list[Finding] = []
    for parsed in parsed_files:
        for entry in parsed.entries:
            if PLACEHOLDER_RE.match(entry.value.strip()):
                findings.append(
                    Finding("W005", "warning", parsed.path, entry.line,
                            f"{entry.key!r} still holds a placeholder value "
                            f"{entry.value.strip()!r}; fill in the real secret")
                )
    return findings


def lint_example(parsed_files: list[ParsedFile], example_path: str) -> list[Finding]:
    """Diff .env files against a .env.example template."""
    example = parse_file(example_path)
    # Empty values are the norm in a template, so a template's own
    # W001 findings are noise; only its syntax errors matter here.
    findings = [f for f in example.findings if f.code != "W001"]
    example_keys = {entry.key for entry in example.entries}
    env_keys: dict[str, ParsedFile] = {}
    for parsed in parsed_files:
        for entry in parsed.entries:
            env_keys.setdefault(entry.key, parsed)

    for key in sorted(example_keys):
        if key not in env_keys:
            findings.append(
                Finding("E005", "error", example_path, 0,
                        f"key {key!r} is required by {example_path} but missing "
                        "from every .env file checked")
            )
    for key in sorted(env_keys):
        if key not in example_keys:
            parsed = env_keys[key]
            line = next((e.line for e in parsed.entries if e.key == key), 0)
            findings.append(
                Finding("W006", "warning", parsed.path, line,
                        f"key {key!r} is not in {example_path}; add it there "
                        "or remove it if it is no longer used")
            )
    return findings


def lint(paths: list[str], example_path: str | None) -> tuple[list[Finding], dict[str, int]]:
    """Lint every file and return (findings, counts)."""
    parsed_files = [parse_file(path) for path in paths]
    findings: list[Finding] = []
    for parsed in parsed_files:
        findings.extend(parsed.findings)
    findings.extend(lint_interpolations(parsed_files))
    findings.extend(lint_placeholders(parsed_files))
    if example_path:
        findings.extend(lint_example(parsed_files, example_path))

    findings.sort(key=lambda f: (f.path, f.line, f.code))
    errors = sum(1 for f in findings if f.severity == "error")
    warnings = sum(1 for f in findings if f.severity == "warning")
    counts = {"files": len(paths), "errors": errors, "warnings": warnings}
    return findings, counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="envlint",
        description="Lint .env files: duplicate keys, bad names, unclosed "
        "quotes, undefined ${VAR} references, and drift from .env.example.",
    )
    parser.add_argument("files", nargs="+", metavar="FILE",
                        help=".env file(s) to lint")
    parser.add_argument("--example", metavar="FILE",
                        help="a .env.example template every key must match")
    parser.add_argument("--json", metavar="FILE",
                        help="write a machine-readable report to FILE")
    parser.add_argument("--strict", action="store_true",
                        help="fail (exit 1) on warnings as well as errors")
    parser.add_argument("--quiet", "-q", action="store_true",
                        help="print only the summary line")
    args = parser.parse_args(argv)

    findings, counts = lint(args.files, args.example)

    if args.json:
        report = {
            "files": args.files,
            "errors": counts["errors"],
            "warnings": counts["warnings"],
            "findings": [
                {"code": f.code, "severity": f.severity, "file": f.path,
                 "line": f.line, "message": f.message}
                for f in findings
            ],
        }
        with open(args.json, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=2)
            handle.write("\n")

    if not args.quiet:
        for finding in findings:
            print(finding.text())

    summary = (
        f"{counts['files']} file(s) checked, "
        f"{counts['errors']} error(s), {counts['warnings']} warning(s)."
    )
    print(summary)
    if counts["errors"] or (args.strict and counts["warnings"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
