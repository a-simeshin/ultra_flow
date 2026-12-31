"""B1 checks the whole change, including when scope reports a single task."""

from pathlib import Path

from ultra_flow import project
from ultra_flow.gates import evaluate_principle, size


def check(root: Path, contract: dict, settings: dict, phase: str) -> dict:
    if phase == "plan":
        total = sum(task.get("estimate_lines", 0) for task in contract["tasks"])
        report = {"total": total, "limit": size.limit(settings)}
        action = "DECOMPOSE"
    else:
        report = size.measure(root, contract, settings)
        action = "ESCALATE"
    total, limit = report["total"], report["limit"]
    if total <= limit:
        return {"verdict": "pass", "report": report}
    return {"verdict": "fail", "action": action, "report": report,
            "reason": f"B1 {total} production lines exceed the limit of {limit}"}


def evaluate(p: project.Project, name: str, contract: dict, phase: str) -> dict | None:
    return evaluate_principle(p, name, "b1", lambda settings: check(p.root, contract, settings, phase))
