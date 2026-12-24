#!/usr/bin/env python3
"""depcheck - audit Python imports against requirements.txt.

A project that imports a package it never declared works on the
machine where that package happens to be installed and breaks on a
clean one. The reverse, a declared package nothing imports, is dead
weight that still gets installed, scanned and updated. depcheck
parses every .py file with the ast module (so imports inside strings
and comments do not count), separates standard-library and local
imports from third-party ones, and compares the third-party set
against requirements.txt.

    $ depcheck.py ~/Projects/my-app
    Missing from requirements.txt (imported but not declared):
      requests  (app/main.py:3, app/client.py:1)
    Declared but never imported:
      flask
    Checked 12 file(s): 4 third-party import(s), 3 declared.

Import names and distribution names often differ (import yaml is
PyYAML, import PIL is Pillow, import cv2 is opencv-python); the
common aliases are mapped, and names are compared the PEP 503 way
(case-insensitive, runs of -_. treated as one -). Imports guarded
by try/except ImportError are reported as optional instead of
missing, because the code already handles their absence. Literal
importlib.import_module("x") and __import__("x") calls count too.
Nested -r includes in requirements files are followed.

Exit codes: 0 = declarations match imports, 1 = missing imports
(or unused ones too, with --strict), 2 = bad arguments or I/O
error. Stdlib only, no dependencies.
"""

import argparse
import ast
import json
import re
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

# import name -> distribution name, where they differ
ALIASES = {
    "yaml": "pyyaml",
    "pil": "pillow",
    "cv2": "opencv-python",
    "sklearn": "scikit-learn",
    "bs4": "beautifulsoup4",
    "dotenv": "python-dotenv",
    "crypto": "pycryptodome",
    "cryptodome": "pycryptodomex",
    "jwt": "pyjwt",
    "dateutil": "python-dateutil",
    "attr": "attrs",
    "attrs": "attrs",
    "serial": "pyserial",
    "usb": "pyusb",
    "git": "gitpython",
    "github": "pygithub",
    "fitz": "pymupdf",
    "docx": "python-docx",
    "pptx": "python-pptx",
    "magic": "python-magic",
    "slugify": "python-slugify",
    "telegram": "python-telegram-bot",
    "discord": "discord-py",
    "opengl": "pyopengl",
    "wx": "wxpython",
    "gi": "pygobject",
    "win32api": "pywin32",
    "win32com": "pywin32",
    "pythoncom": "pywin32",
    "skimage": "scikit-image",
    "mpl_toolkits": "matplotlib",
    "google": "google-api-python-client",
    "grpc": "grpcio",
    "zmq": "pyzmq",
    "yaml_env_tag": "yaml-env-tag",
}

SKIP_DIRS = {
    ".git", ".hg", ".svn", "__pycache__", "node_modules",
    ".venv", "venv", "env", ".tox", ".mypy_cache", ".pytest_cache",
    "build", "dist", ".eggs",
}

REQ_NAME_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?")


def normalise(name):
    """PEP 503 normalisation for distribution names."""
    return re.sub(r"[-_.]+", "-", name).lower()


def distribution_for(import_name):
    return normalise(ALIASES.get(import_name.lower(), import_name))


class ImportCollector(ast.NodeVisitor):
    """Collect top-level import names, noting try/except-guarded ones."""

    def __init__(self):
        self.required = defaultdict(list)   # name -> [line, ...]
        self.optional = defaultdict(list)
        self._try_depth = 0

    def _record(self, name, line):
        if not name:
            return
        top = name.split(".")[0]
        bucket = self.optional if self._try_depth else self.required
        bucket[top].append(line)

    def visit_Import(self, node):
        for alias in node.names:
            self._record(alias.name, node.lineno)

    def visit_ImportFrom(self, node):
        if node.level == 0:  # relative imports are local by definition
            self._record(node.module or "", node.lineno)

    def visit_Try(self, node):
        guarded = any(
            handler.type is None
            or (isinstance(handler.type, ast.Name)
                and handler.type.id in ("ImportError", "ModuleNotFoundError",
                                        "Exception"))
            or (isinstance(handler.type, ast.Tuple)
                and any(isinstance(elt, ast.Name)
                        and elt.id in ("ImportError", "ModuleNotFoundError")
                        for elt in handler.type.elts))
            for handler in node.handlers
        )
        if guarded:
            self._try_depth += 1
            for stmt in node.body:
                self.visit(stmt)
            self._try_depth -= 1
            for stmt in node.handlers + node.orelse + node.finalbody:
                self.visit(stmt)
        else:
            self.generic_visit(node)

    def visit_Call(self, node):
        func = node.func
        dynamic = (
            (isinstance(func, ast.Name) and func.id == "__import__")
            or (isinstance(func, ast.Attribute)
                and func.attr == "import_module")
        )
        if (dynamic and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)):
            self._record(node.args[0].value, node.lineno)
        self.generic_visit(node)


def local_module_names(root, py_files):
    """Names importable from the tree itself: module stems and packages.

    A directory counts as a package when it holds __init__.py; plain
    .py files contribute their stem. src/ layouts work because the
    walk covers the whole tree, not just the top level.
    """
    names = set()
    for path in py_files:
        if path.name == "__init__.py":
            names.add(path.parent.name)
        else:
            names.add(path.stem)
    for path in root.rglob("__init__.py"):
        if not any(part in SKIP_DIRS for part in path.parts):
            names.add(path.parent.name)
    return names


def parse_requirements(path, seen=None):
    """Return {normalised distribution: original spelling}."""
    declared = {}
    seen = seen if seen is not None else set()
    resolved = path.resolve()
    if resolved in seen:
        return declared
    seen.add(resolved)
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith(("-r ", "--requirement ")):
            include = line.split(None, 1)[1].strip()
            declared.update(parse_requirements(path.parent / include, seen))
            continue
        if line.startswith("-"):
            # -e editable installs, --index-url and friends: an
            # editable VCS line may carry #egg=name
            egg = re.search(r"#egg=([A-Za-z0-9._-]+)", line)
            if egg:
                declared[normalise(egg.group(1))] = egg.group(1)
            continue
        line = line.split(" #", 1)[0].split(";")[0].strip()  # comment, marker
        if "://" in line or line.startswith(("git+", "hg+", "svn+")):
            egg = re.search(r"#egg=([A-Za-z0-9._-]+)", line)
            if egg:
                declared[normalise(egg.group(1))] = egg.group(1)
            continue
        match = REQ_NAME_RE.match(line)
        if match:
            declared[normalise(match.group(0))] = match.group(0)
    return declared


def audit(root, requirements_path):
    py_files = sorted(
        p for p in root.rglob("*.py")
        if not any(part in SKIP_DIRS for part in p.relative_to(root).parts)
    )
    local = local_module_names(root, py_files)
    stdlib = getattr(sys, "stdlib_module_names", set())

    required = defaultdict(list)   # distribution -> ["file:line", ...]
    optional = defaultdict(list)
    parse_errors = []
    for path in py_files:
        rel = path.relative_to(root).as_posix()
        try:
            tree = ast.parse(path.read_text(encoding="utf-8",
                                            errors="replace"),
                             filename=str(path))
        except SyntaxError as exc:
            parse_errors.append(f"{rel}:{exc.lineno}: {exc.msg}")
            continue
        collector = ImportCollector()
        collector.visit(tree)
        for bucket, target in ((collector.required, required),
                               (collector.optional, optional)):
            for name, lines in bucket.items():
                if name in stdlib or name in local or name == "__future__":
                    continue
                dist = distribution_for(name)
                target[dist].extend(f"{rel}:{line}" for line in lines)
    # An import that is required anywhere is not optional.
    for dist in list(optional):
        if dist in required:
            del optional[dist]

    declared = {}
    if requirements_path is not None:
        declared = parse_requirements(requirements_path)

    missing = {d: sorted(set(locs)) for d, locs in required.items()
               if d not in declared}
    unused = sorted(d for d in declared if d not in required
                    and d not in optional)
    return {
        "files_checked": len(py_files),
        "third_party": sorted(required),
        "optional": {d: sorted(set(locs)) for d, locs in optional.items()
                     if d not in declared},
        "declared": sorted(declared),
        "missing": missing,
        "unused": unused,
        "parse_errors": parse_errors,
    }


def print_report(result, requirements_path):
    if result["parse_errors"]:
        print("Could not parse:")
        for error in result["parse_errors"]:
            print(f"  {error}")
    if requirements_path is None:
        print("No requirements.txt found; every third-party import "
              "counts as undeclared.")
    if result["missing"]:
        print("Missing from requirements (imported but not declared):")
        for dist in sorted(result["missing"]):
            where = ", ".join(result["missing"][dist][:4])
            extra = len(result["missing"][dist]) - 4
            if extra > 0:
                where += f", +{extra} more"
            print(f"  {dist}  ({where})")
    if result["optional"]:
        print("Optional imports (guarded, not declared):")
        for dist in sorted(result["optional"]):
            print(f"  {dist}  ({', '.join(result['optional'][dist][:4])})")
    if result["unused"]:
        print("Declared but never imported:")
        for dist in result["unused"]:
            print(f"  {dist}")
    if not result["missing"] and not result["unused"]:
        print("Declarations match imports.")
    print(f"Checked {result['files_checked']} file(s): "
          f"{len(result['third_party'])} third-party import(s), "
          f"{len(result['declared'])} declared.")


def self_test():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "app").mkdir()
        (root / "app" / "__init__.py").write_text("")
        (root / "app" / "main.py").write_text(
            "import os\n"                       # stdlib
            "import requests\n"                 # declared
            "import yaml\n"                     # alias -> PyYAML, missing
            "from app import helpers\n"         # local package
            "from . import helpers as h2\n"     # relative
            "try:\n"
            "    import ujson\n"                # optional
            "except ImportError:\n"
            "    ujson = None\n"
            "import importlib\n"
            "mod = importlib.import_module('rich')\n"  # dynamic, missing
        )
        (root / "app" / "helpers.py").write_text("import json\n")
        (root / "requirements.txt").write_text(
            "# comment\n"
            "requests>=2.31\n"
            "Flask==3.0  # unused\n"
            "-r extra.txt\n"
        )
        (root / "extra.txt").write_text("click\n")  # also unused
        result = audit(root, root / "requirements.txt")
        assert sorted(result["missing"]) == ["pyyaml", "rich"], result
        assert result["unused"] == ["click", "flask"], result
        assert sorted(result["optional"]) == ["ujson"], result
        assert result["files_checked"] == 3, result
        assert "requests" in result["third_party"], result
        # PEP 503: declaring PyYAML clears the yaml import.
        (root / "requirements.txt").write_text("requests\nPyYAML\nrich\n")
        result = audit(root, root / "requirements.txt")
        assert result["missing"] == {}, result
        assert result["unused"] == [], result
    print("All dependency auditor checks passed.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Audit Python imports against requirements.txt.")
    parser.add_argument("root", nargs="?", default=".",
                        help="project directory to scan (default: .)")
    parser.add_argument("-r", "--requirements",
                        help="requirements file (default: "
                             "<root>/requirements.txt if present)")
    parser.add_argument("--strict", action="store_true",
                        help="also fail on declared-but-unused packages")
    parser.add_argument("--json", action="store_true",
                        help="print the result as JSON")
    parser.add_argument("--self-test", action="store_true",
                        help="run the built-in checks and exit")
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()

    root = Path(args.root)
    if not root.is_dir():
        print(f"depcheck: not a directory: {root}", file=sys.stderr)
        return 2
    if args.requirements:
        requirements = Path(args.requirements)
        if not requirements.is_file():
            print(f"depcheck: no such file: {requirements}",
                  file=sys.stderr)
            return 2
    else:
        candidate = root / "requirements.txt"
        requirements = candidate if candidate.is_file() else None

    try:
        result = audit(root, requirements)
    except OSError as exc:
        print(f"depcheck: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print_report(result, requirements)

    if result["missing"] or (args.strict and result["unused"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
