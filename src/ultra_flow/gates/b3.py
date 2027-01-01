"""B3: a task's check must fail without the task's product changes and pass with them."""

import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

from ultra_flow import config, project, state
from ultra_flow.gates import evaluate_principle, size
from ultra_flow.run import run_project_command
from ultra_flow.scan.b1 import is_test

RUNS = "runs/b3"


class RestoreError(RuntimeError):
    pass


def _sha(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def _command(p: project.Project, task: dict):
    if task.get("check"):
        return task["check"], None
    for entry in config._read(p.state / "config.toml").get("paths", []):
        fast = isinstance(entry, dict) and (entry.get("check") or {}).get("fast")
        if fast and any(fnmatch.fnmatch(f, entry.get("glob", "")) for f in task["files"]):
            return fast, entry["check"].get("fast_timeout_s")
    return None, None


def restore(p: project.Project, run: Path) -> list[str]:
    """Put every product file back from the backup, verify by sha256, then drop the backup. Returns the paths."""
    manifest = run / "manifest.json"
    if not manifest.is_file():  # crashed before the revert began: the working tree was never touched
        shutil.rmtree(run)
        return []
    saved = json.loads(manifest.read_text(encoding="utf-8"))
    for rel, digest in saved.items():
        target = p.root / rel
        if digest is None:
            target.unlink(missing_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(run / "backup" / rel, target)
            # Newer than the reverted copy, so mtime-based caches (Python bytecode, make) rebuild from it.
            if target.is_file():
                os.utime(target, (time.time() + 2, time.time() + 2))
    wrong = [rel for rel, digest in saved.items() if _sha(p.root / rel) != digest]
    if wrong:
        raise RestoreError(f"B3: restored files differ from the backup: {', '.join(wrong)}; the backup is in {run / 'backup'}")
    shutil.rmtree(run)
    return sorted(saved)


def recover(p: project.Project) -> list[str]:
    """Restore any backup a crashed B3 run left behind; returns one report line per restored task."""
    root = p.state / RUNS
    lines = []
    for run in sorted(root.iterdir()) if root.is_dir() else []:
        restored = restore(p, run)
        lines.append(f"uf: B3 restored {len(restored)} product files of task {run.name} after an interrupted run")
    return lines


def _revert(p: project.Project, base: str, rel: str) -> None:
    shown = subprocess.run(["git", "show", f"{base}:{rel}"], cwd=p.root, capture_output=True, check=False)
    target = p.root / rel
    if shown.returncode:
        target.unlink(missing_ok=True)  # new in the task
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(shown.stdout)


def check(p: project.Project, name: str, contract: dict, task_id: str, changed: list[str]) -> dict:
    task = next(t for t in contract["tasks"] if t["id"] == task_id)
    own = set(task["files"]) | set(task.get("tests") or [])
    outside = sorted(set(changed) - own)
    if outside:
        return {"verdict": "fail", "reason": f"B3: refusing to revert while files outside task {task_id} changed: {', '.join(outside)}"}
    cmd, timeout = _command(p, task)
    if not cmd:
        return {"verdict": "fail", "reason": f"B3: task {task_id} has no check command (task check or check.fast in [[paths]])"}
    product = sorted(f for f in task["files"] if not is_test(f))
    if not product:
        return {"verdict": "pass", "reason": f"B3: task {task_id} has no product files"}
    base = contract.get("base_sha") or size.default_base(p.root)
    run = p.state / RUNS / re.sub(r"[^A-Za-z0-9_.-]", "_", task_id)
    if run.exists():
        restore(p, run)
    (run / "backup").mkdir(parents=True)
    saved = {}
    for rel in product:
        if (p.root / rel).is_file():
            (run / "backup" / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p.root / rel, run / "backup" / rel)
        saved[rel] = _sha(p.root / rel)
    state.write_json(run / "manifest.json", saved)
    try:
        for rel in product:
            _revert(p, base, rel)
        without = run_project_command(p, f"b3-{task_id}-without", cmd, timeout)
    finally:
        restore(p, run)
    if without.rejected:
        return {"verdict": "fail", "reason": f"B3: {without.detail} (task {task_id}, log {without.log_path})"}
    if without.exit_code == 0:
        return {"verdict": "fail", "reason": f"B3: check does not fail without the change (task {task_id}, log {without.log_path})"}
    with_change = run_project_command(p, f"b3-{task_id}-with", cmd, timeout)
    if with_change.exit_code:
        reason = with_change.detail or "check fails with the change"
        return {"verdict": "fail", "reason": f"B3: {reason} (task {task_id}, log {with_change.log_path})"}
    return {"verdict": "pass"}


def evaluate(p: project.Project, name: str, contract: dict, task_id: str, changed: list[str]) -> dict | None:
    return evaluate_principle(p, name, "b3", lambda _: check(p, name, contract, task_id, changed))
