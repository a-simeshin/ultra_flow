"""Shared issue contract and tracker conventions."""

import re
from pathlib import Path


def _triage_roles(path: Path, labels: list) -> list[str]:
    names = {label["name"] for label in labels}
    roles = []
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [cell.strip().strip("`") for cell in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and cells[1] in names:
            roles.append(cells[0])
    return roles


def _contract(data: dict) -> str:
    for comment in reversed(data["comments"]):
        text = comment["body"].strip()
        match = re.match(r"^#{1,6}[ \t]+agent[ -]brief[ \t]*:?[ \t]*\r?\n", text, re.IGNORECASE)
        if match and (brief := text[match.end():].strip()):
            return brief
    return data["body"]


def _blockers(body: str) -> list[int]:
    groups = re.findall(r"\bblocked by[ \t]*:?[ \t]*(#\d+(?:[ \t]*,[ \t]*#\d+)*)", body, re.IGNORECASE)
    return list(dict.fromkeys(int(n) for group in groups for n in re.findall(r"#(\d+)", group)))


def normalize(root: Path, data: dict) -> dict:
    if not isinstance(data, dict) or not isinstance(data.get("body"), str) or not isinstance(data.get("comments"), list):
        raise TypeError("invalid issue body or comments")
    data["contract"] = _contract(data)
    data["blockers"] = list(dict.fromkeys([*data.get("blockers", []), *_blockers(data["body"])]))
    mapping = root / "docs/agents/triage-labels.md"
    if mapping.is_file():
        data["triage_roles"] = _triage_roles(mapping, data["labels"])
    return data
