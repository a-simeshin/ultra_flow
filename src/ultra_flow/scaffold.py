"""uf new module|profile|stack <name>: a scaffold with a failing and a passing example."""

import argparse
import json
import re
import sys
from pathlib import Path

from ultra_flow import project

CHECK = '''# /// script
# dependencies = []
# ///
"""{id}: read the uf module request on stdin, print a verdict on stdout (docs/modules.md)."""

import json
import sys

request = json.load(sys.stdin)
# The scaffold passes everything, so uf module test reports the missed fail fixture until the rule is written.
print(json.dumps({{"verdict": "pass"}}))
'''

MODULE = '''id = "{id}"
description = "Describe the rule in one line"
events = ["pre_tool"]
command = ["uv", "run", "--script", "{{dir}}/check.py"]
fail = "closed"
default_mode = "warn"
fixtures = ["fixtures/fail", "fixtures/pass"]
'''

PROFILE = '''# Profile {name} (docs/profiles.md). Fields describe the discipline; other tables are config layered as profile:{name}.
name = "{name}"
# extends = "base"
product = "software"  # a product kind, or a list of globs counted by B1
exclude = []
triggers = []
deny_commands = []

[indicators]
globs = []
dependencies = []

[checks]
# fast = "make test-fast"
# full = "make test"

[modules]
'''


def _fixtures(root: Path) -> None:
    for kind, text in (("fail", "This example breaks the rule.\n"), ("pass", "This example follows the rule.\n")):
        d = root / "fixtures" / kind
        (d / "files").mkdir(parents=True)
        (d / "files/example.txt").write_text(text, encoding="utf-8", newline="\n")
        (d / "request.json").write_text(json.dumps({"paths": ["example.txt"]}, indent=1) + "\n", encoding="utf-8", newline="\n")


def add(p: argparse.ArgumentParser) -> None:
    sub = p.add_subparsers(dest="kind", required=True)
    for kind in ("module", "profile"):
        sub.add_parser(kind).add_argument("name")
    sub.add_parser("stack").add_argument("--project", dest="name", required=True, metavar="NAME")


def run(args: argparse.Namespace) -> int:
    p = project.find(Path(args.project))
    if p is None:
        print(f"uf: no uf project at {args.project}", file=sys.stderr)
        return 2
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", args.name):
        print(f"uf: {args.name!r}: use lowercase letters, digits and dashes", file=sys.stderr)
        return 1
    root = p.state / f"{args.kind}s" / args.name
    if root.exists():
        print(f"uf: {root} already exists", file=sys.stderr)
        return 1
    root.mkdir(parents=True)
    if args.kind == "stack":
        (root / "knowledge").mkdir()
        (root / "knowledge/.gitkeep").touch()
        (root / "stack.toml").write_text(
            'knowledge = "knowledge"\n\n[commands]\n# Replace this example with your stack check.\n'
            'test = ["python", "check.py"]\n', encoding="utf-8", newline="\n")
        for kind, code in (("failing", 1), ("passing", 0)):
            fixture = root / "fixtures" / kind
            fixture.mkdir(parents=True)
            (fixture / "check.py").write_text(f"raise SystemExit({code})\n", encoding="utf-8", newline="\n")
        print(f"created {p.rel(root)}; customize the fixtures and run uf doctor")
        return 0
    if args.kind == "module":
        (root / "module.toml").write_text(MODULE.format(id=args.name), encoding="utf-8", newline="\n")
        (root / "check.py").write_text(CHECK.format(id=args.name), encoding="utf-8", newline="\n")
    else:
        (root / "profile.toml").write_text(PROFILE.format(name=args.name), encoding="utf-8", newline="\n")
        (root / "knowledge").mkdir()
        (root / "knowledge/.gitkeep").touch()
    _fixtures(root)
    print(f"created {p.rel(root)}; write the rule, then run uf module test {args.name}" if args.kind == "module" else f"created {p.rel(root)}")
    return 0
