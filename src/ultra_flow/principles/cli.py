import argparse
from pathlib import Path

from ultra_flow import project
from ultra_flow.principles.config import summary
from ultra_flow.principles.registry import PRINCIPLES


def add(p: argparse.ArgumentParser) -> None:
    p.add_argument("action", choices=["list", "summary"])
    p.add_argument("-C", dest="project", metavar="PATH", default=argparse.SUPPRESS)
    p.add_argument("--format", choices=["md"], default="md")


def run(args: argparse.Namespace) -> int:
    if args.action == "summary":
        root = Path(args.project)
        found = project.find(root)
        print(summary(found.state if found else root / project.STATE))
        return 0
    print("| ID | Principle | Level | Group | Default mode | Scope | Enforcement |")
    print("|---|---|---|---|---|---|---|")
    for p in PRINCIPLES:
        print(f"| {p.id} | {p.principle} | {p.level} | {p.group} | {p.default_mode} | {p.scope} | {p.check} |")
    return 0
