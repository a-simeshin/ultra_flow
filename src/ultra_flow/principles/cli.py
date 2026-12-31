import argparse

from ultra_flow.principles.registry import PRINCIPLES


def add(p: argparse.ArgumentParser) -> None:
    p.add_argument("action", choices=["list"])
    p.add_argument("--format", choices=["md"], default="md")


def run(args: argparse.Namespace) -> int:
    print("| ID | Principle | Level | Group | Default mode | Scope | Enforcement |")
    print("|---|---|---|---|---|---|---|")
    for p in PRINCIPLES:
        print(f"| {p.id} | {p.principle} | {p.level} | {p.group} | {p.default_mode} | {p.scope} | {p.check} |")
    return 0
