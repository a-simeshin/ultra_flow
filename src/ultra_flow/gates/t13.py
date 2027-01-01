"""Apply the opt-in Angry Tests rules to changed tests."""

from pathlib import Path

from ultra_flow import project
from ultra_flow.gates import evaluate_principle, size
from ultra_flow.scan import t13
from ultra_flow.scan.b1 import is_test
from ultra_flow.scan.diff import working_lines


def check(root: Path, contract: dict) -> dict:
    base = contract.get("base_sha") or size.default_base(root)
    problems = []
    for path, lines in working_lines(root, base).items():
        file = root / path
        if file.suffix not in t13.SUFFIXES or not is_test(path) or file.is_symlink():
            continue
        text = file.read_text(encoding="utf-8")
        for line, reason in t13.find(Path(path), text, lines):
            problems.append(f"{path}:{line}: {reason}")
    if problems:
        return {"verdict": "fail", "reason": "T13: " + "; ".join(problems)}
    return {"verdict": "pass"}


def evaluate(p: project.Project, name: str, contract: dict) -> dict | None:
    return evaluate_principle(p, name, "t13", lambda _: check(p.root, contract))
