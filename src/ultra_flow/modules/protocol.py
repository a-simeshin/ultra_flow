"""One protocol for every module: JSON on stdin, a JSON verdict on stdout."""

import json
import os
import subprocess
from pathlib import Path

from ultra_flow.modules import Manifest

SCHEMA_VERSION = 1
DEFAULT_TIMEOUT = 10


def request(m: Manifest, event: dict, project: Path, change: str | None, contract: dict | None, mode: str, paths: list[str]) -> dict:
    return {"schema_version": SCHEMA_VERSION, "module": m.id, "event": event, "project": str(project), "change": change,
            "contract": contract, "params": m.params, "mode": mode, "paths": paths}


def _broken(m: Manifest, why: str, report: Path | None) -> dict:
    if m.fail == "closed":
        return {"verdict": "fail", "reason": f"uf: module {m.id} failed ({why}); it fails closed", "findings": [], "context": ""}
    if report is not None:
        report.parent.mkdir(parents=True, exist_ok=True)
        with report.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps({"module": m.id, "failed_open": why}) + "\n")
    return {"verdict": "pass", "reason": f"uf: module {m.id} failed ({why}); it fails open", "findings": [], "context": ""}


def run(m: Manifest, payload: dict, cwd: Path, report: Path | None = None) -> dict:
    if m.pack:
        return _broken(m, "executable pack code stays off until uf trust exists", report)
    timeout = m.params.get("timeout", DEFAULT_TIMEOUT)
    try:
        argv = [a.replace("{dir}", str(m.path.parent)) for a in m.command]
        r = subprocess.run(argv, input=json.dumps(payload), capture_output=True, text=True, cwd=cwd,
                           timeout=timeout, env={**os.environ, "PYTHONUTF8": "1"}, check=False, encoding="utf-8")
    except subprocess.TimeoutExpired:
        return _broken(m, f"timed out after {timeout} s", report)
    except OSError as exc:
        return _broken(m, f"cannot start: {exc}", report)
    try:
        out = json.loads(r.stdout)
        if out.get("verdict") not in ("pass", "fail"):
            raise ValueError("verdict must be pass or fail")
    except (ValueError, AttributeError) as exc:
        return _broken(m, f"exit {r.returncode}, no valid verdict: {exc}; stderr: {r.stderr.strip()[:200]}", report)
    return {"reason": "", "findings": [], "context": "", **out}
