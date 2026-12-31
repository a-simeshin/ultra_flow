"""The uf command."""

import argparse
import os
import sys
from collections.abc import Callable

from ultra_flow import __version__

# name -> (help, add_arguments, run). Later commands register here in one line.
COMMANDS: dict[str, tuple[str, Callable[[argparse.ArgumentParser], None], Callable[[argparse.Namespace], int]]] = {}


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="uf")
    p.add_argument("--version", action="version", version=f"uf {__version__}")
    p.add_argument("-C", dest="project", metavar="PATH", default=".", help="act on this project (default: current directory)")
    sub = p.add_subparsers(dest="command")
    for name, (help_, add, _) in COMMANDS.items():
        add(sub.add_parser(name, help=help_))
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if not os.path.isdir(args.project):
        print(f"uf: no such directory: {args.project}", file=sys.stderr)
        return 2
    if not args.command:
        parser().print_help()
        return 0
    return COMMANDS[args.command][2](args)


if __name__ == "__main__":
    sys.exit(main())
