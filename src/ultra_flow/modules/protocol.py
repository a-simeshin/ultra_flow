"""One protocol for every module: JSON on stdin, a JSON verdict on stdout."""

import json
import os
import subprocess
import sys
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


class CallError(Exception):
    """A module that timed out, could not start or printed no JSON object; the message says which."""


def python_argv(argv: list[str]) -> list[str]:
    """A pack command starting with `python` runs on uf's own interpreter: on Windows the `python` on PATH lacks ultra_flow."""
    return [sys.executable, *argv[1:]] if argv and argv[0] in ("python", "python3") else argv


def call(m: Manifest, payload: dict, cwd: Path, timeout: float | None = None, strict: bool = False) -> dict:
    """Run a module command once and return its JSON object; raise CallError otherwise (strict: also on a non-zero exit)."""
    timeout = timeout or m.params.get("timeout", DEFAULT_TIMEOUT)
    try:
        argv = python_argv([a.replace("{dir}", str(m.path.parent)) for a in m.command])
        r = subprocess.run(argv, input=json.dumps(payload), capture_output=True, text=True, cwd=cwd,
                           timeout=timeout, env={**os.environ, "PYTHONUTF8": "1"}, check=False, encoding="utf-8")
    except subprocess.TimeoutExpired:
        raise CallError(f"timed out after {timeout} s") from None
    except OSError as exc:
        raise CallError(f"cannot start: {exc}") from None
    try:
        out = json.loads(r.stdout)
        if not isinstance(out, dict):
            raise TypeError("expected a JSON object")
    except (TypeError, ValueError) as exc:
        raise CallError(f"exit {r.returncode}, invalid JSON: {exc}; stderr: {r.stderr.strip()[:200]}") from None
    if strict and r.returncode:
        raise CallError(f"exit {r.returncode}; stderr: {r.stderr.strip()[:200]}")
    return out


def run(m: Manifest, payload: dict, cwd: Path, report: Path | None = None) -> dict:
    if m.pack:
        return _broken(m, "executable pack code stays off until uf trust exists", report)
    try:
        out = call(m, payload, cwd)
        if out.get("verdict") not in ("pass", "fail"):
            raise CallError(f"no valid verdict: {out.get('verdict')!r}")
    except CallError as exc:
        return _broken(m, str(exc), report)
    return {"reason": "", "findings": [], "context": "", **out}
