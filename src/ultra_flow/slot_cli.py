"""Read prompt extensions from the package, user and project."""

import argparse
import re
from pathlib import Path

from ultra_flow import config, project, render

PACKAGE = Path(__file__).with_name("slots")
SHOWN = re.compile(r"`uf slot show (?:-- )?(" + render.SLOT_NAME.pattern + r")`")


def slot_name(value: str) -> str:
    if not render.SLOT_NAME.fullmatch(value):
        raise argparse.ArgumentTypeError("invalid slot name")
    return value


def add(p) -> None:
    actions = p.add_subparsers(dest="action", required=True)
    actions.add_parser("show").add_argument("name", type=slot_name)
    actions.add_parser("list")


def layers(current: project.Project | None) -> dict[str, Path]:
    found = {"package": PACKAGE, "user": config.user_file().parent / "slots"}
    if current:
        found["project"] = current.state / "slots"
    return found


def text(name: str, current: project.Project | None) -> str:
    """The slot's text from every layer, package first, project last."""
    parts = [(d / f"{name}.md").read_text(encoding="utf-8").strip() for d in layers(current).values() if (d / f"{name}.md").is_file()]
    return "\n\n".join(p for p in parts if p)


def run(args) -> int:
    layers_ = layers(project.find(Path(args.project)))

    if args.action == "show":
        for source, directory in layers_.items():
            path = directory / f"{args.name}.md"
            if path.is_file():
                text = path.read_text(encoding="utf-8")
                print(f"## {source}")
                print(text, end="" if text.endswith("\n") else "\n")
        return 0

    used = set()  # from the generated adapters: they ship in the package, flow/ does not
    for path in render.adapters_dir().rglob("*"):
        if path.is_file():
            used.update(SHOWN.findall(path.read_text(encoding="utf-8")))
    defined: dict[str, list[str]] = {}
    for source, directory in layers_.items():
        for path in directory.glob("*.md"):
            if path.is_file():
                defined.setdefault(path.stem, []).append(source)
    for name in sorted(used | defined.keys()):
        sources = ", ".join(defined.get(name, [])) or "none"
        status = "" if name in used else " (unknown)"
        print(f"{name}\t{sources}{status}")
    return 0
