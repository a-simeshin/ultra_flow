import re
import sys
from pathlib import Path

from ultra_flow.contract import cli

FIELDS = ("file", "symbol", "ceiling", "upgrade path")


def _lines(path):
    if not path.is_file():
        return
    fence = None
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if fence:
            if line.strip().startswith(fence):
                fence = None
        elif line.strip().startswith(("```", "~~~")):
            fence = line.strip()[:3]
        elif line.strip():
            yield number, line.rstrip()


def shortcuts(path):
    active = False
    for number, line in _lines(path):
        if line.startswith(("# ", "## ")):
            active = line == "## Shortcuts"
        elif active:
            row = line.strip()
            if row.startswith(("- ", "* ", "+ ")):
                row = row[2:]
            else:
                row = row.removeprefix("|").removesuffix("|")
            cells = [cell.strip() for cell in row.split("|")]
            if tuple(c.lower() for c in cells) == FIELDS or all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
                continue
            missing = [key for i, key in enumerate(FIELDS) if i >= len(cells) or not cells[i]]
            error = ""
            if missing or len(cells) != len(FIELDS):
                error = f"{path.name}:{number}: shortcut needs {', '.join(missing or FIELDS)}"
            yield cells, error


def _errors(folder):
    headings = {line for _, line in _lines(folder / "proposal.md")}
    for heading in ("## Not doing", "## Reused"):
        if heading not in headings:
            yield f"proposal.md needs {heading}"
    for _, error in shortcuts(folder / "design.md"):
        if error:
            yield error


def check(folder):
    errors = list(_errors(folder))
    return {"verdict": "fail", "reason": "\n".join(errors)} if errors else {"verdict": "pass"}


def run(req):
    change = req.get("change") or (req.get("contract") or {}).get("name")
    return check(Path(req["project"]) / "openspec/changes" / change) if change else {"verdict": "pass"}


def debt(args):
    p = cli.find_project(args)
    if p is None:
        return 2
    changes = p.root / "openspec/changes"
    print("File\tSymbol\tCeiling\tUpgrade path\tChange")
    failed = False
    for base in (changes, changes / "archive"):
        for path in sorted(base.glob("*/design.md")):
            for cells, error in shortcuts(path):
                if error:
                    print(f"{path.parent.relative_to(p.root)}/{error}", file=sys.stderr)
                    failed = True
                else:
                    print(*cells, path.parent.name, sep="\t")
    return int(failed)
