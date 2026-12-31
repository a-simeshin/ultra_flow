"""B1 checks the whole change, including when scope reports a single task."""

from pathlib import Path

from ultra_flow import config, modules, project
from ultra_flow.gates import size
from ultra_flow.principles import config as principles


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
    module = modules.discover(p.state)["b1"]
    mode = config.mode(config.load(p.state), module.id)
    settings = principles.read(p.state)
    entry = settings.get("principles", {}).get("B1", {})
    if not entry.get("enabled", True) or entry.get("mode") == "off":
        return None
    if mode == "block":
        mode = entry.get("mode", mode)
    return modules.evaluate(module, mode, lambda: check(p.root, contract, settings, phase), modules.report_path(p.state, name))
