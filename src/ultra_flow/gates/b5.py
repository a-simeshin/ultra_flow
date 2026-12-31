"""Keep refactorings separate from behavior changes."""

from pathlib import Path

from ultra_flow import project
from ultra_flow.gates import evaluate_principle, size
from ultra_flow.scan.b1 import is_test, numstat


def check(root: Path, name: str, contract: dict, phase: str) -> dict:
    change = root / "openspec/changes" / name
    deltas = bool(contract.get("scenarios")) or any(change.glob("specs/*/spec.md"))
    skip = contract.get("skip_specs", False)
    if skip == deltas:
        return {"verdict": "fail", "reason": "B5: expected either spec deltas or skip_specs, but not both"}
    if skip and phase == "build":
        base = contract.get("base_sha") or size.default_base(root)
        paths = sorted(old for old, _, deleted in numstat(root, base, None) if deleted and is_test(old))
        if paths:
            return {"verdict": "fail", "reason": f"B5: refactoring modifies existing tests: {', '.join(paths)}"}
    return {"verdict": "pass"}


def evaluate(p: project.Project, name: str, contract: dict, phase: str) -> dict | None:
    return evaluate_principle(p, name, "b5", lambda _: check(p.root, name, contract, phase))
