"""Approval requests and records in .ultra_flow/changes/<name>/approval.json, bound to plan and config."""

import hashlib
import json
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from ultra_flow import config, journal, state
from ultra_flow.contract import model

BY = {"phrase", "command", "auto"}


def _change(state_dir: Path, change: str) -> Path:
    return state_dir / "changes" / change


def plan_of(state_dir: Path, change: str) -> str:
    c = state.read_json(_change(state_dir, change) / "contract.json")
    if c.get("plan_hash"):
        return c["plan_hash"]
    return hashlib.sha256(json.dumps(c, sort_keys=True).encode()).hexdigest()  # a manual contract is its own plan


def approval_hash(state_dir: Path, change: str) -> tuple[str, str]:
    plan, cfg, rules = plan_of(state_dir, change), config.config_hash(state_dir), _principles(state_dir)
    text = f"{plan}\n{cfg}" + (f"\n{rules}" if rules else "")  # no principles.toml: the hash stays as before
    return hashlib.sha256(text.encode()).hexdigest(), cfg


def _principles(state_dir: Path) -> str:
    from ultra_flow.principles import config as principles

    return principles.digest(state_dir)


def read(state_dir: Path, change: str) -> dict | None:
    path = _change(state_dir, change) / "approval.json"
    return state.read_json(path) if path.exists() else None


def mark_stale(state_dir: Path, change: str, base: str, files: list[str]) -> None:
    data = read(state_dir, change) or {"schema_version": state.SCHEMA_VERSION}
    data.update(status="stale", stale_base=base, stale_files=files)
    state.write_json(_change(state_dir, change) / "approval.json", data)
    journal.append(state_dir, change, "stale", base=base, files=files)


def request(state_dir: Path, change: str) -> dict:
    problems = model.validate(state.read_json(_change(state_dir, change) / "contract.json"))
    if problems:
        raise state.StateError(f"{change}: contract is invalid: {'; '.join(problems)}")
    h, cfg = approval_hash(state_dir, change)
    data = {"schema_version": state.SCHEMA_VERSION, "status": "pending", "hash": h, "config_hash": cfg,
            "principles_hash": _principles(state_dir),
            "nonce": os.urandom(2).hex(), "requested_at": datetime.now(UTC).isoformat(timespec="seconds")}
    state.write_json(_change(state_dir, change) / "approval.json", data)
    journal.append(state_dir, change, "approval_requested", hash=h)
    return data


def _git_user(cwd: Path) -> str:
    r = subprocess.run(["git", "config", "user.name"], cwd=cwd, capture_output=True, text=True, check=False)
    return r.stdout.strip() or "unknown"


def _git_branch(cwd: Path) -> str:
    r = subprocess.run(["git", "branch", "--show-current"], cwd=cwd, capture_output=True, text=True, check=False)
    return r.stdout.strip()


def record(state_dir: Path, change: str, by: str, message: str, session: str | None = None, prompt: str | None = None) -> dict:
    if by not in BY:
        raise ValueError(f"by: one of {sorted(BY)}")
    pending = read(state_dir, change)
    if not pending or pending.get("status") != "pending":
        raise state.StateError(f"{change}: no pending approval request; run uf approve --request {change}")
    h, cfg = approval_hash(state_dir, change)
    if h != pending["hash"]:
        raise state.StateError(f"{change}: the plan or configuration changed since the request; request approval again")
    data = {"schema_version": state.SCHEMA_VERSION, "status": "approved", "hash": h, "config_hash": cfg, "by": by,
            "principles_hash": _principles(state_dir),
            "approver": _git_user(state_dir.parent), "branch": _git_branch(state_dir.parent), "message": message, "session": session, "prompt": prompt,
            "requested_at": pending.get("requested_at"), "at": datetime.now(UTC).isoformat(timespec="seconds")}
    state.write_json(_change(state_dir, change) / "approval.json", data)
    journal.append(state_dir, change, "approved", by=by, approver=data["approver"], hash=h)
    return data


def check(state_dir: Path, change: str) -> str | None:
    """None when approved and current, else the reason."""
    a = read(state_dir, change)
    if a and a.get("status") == "stale":
        return f"change {change}: plan is stale; request approval again"
    if not a or a.get("status") != "approved":
        return f"change {change} is not approved"
    h, cfg = approval_hash(state_dir, change)
    if h == a["hash"]:
        return None
    if _principles(state_dir) != a.get("principles_hash", ""):
        return f"change {change} is not approved: principles.toml changed after approval; approve again"
    if cfg != a.get("config_hash"):
        return f"change {change}: configuration changed after approval; approve again"
    return f"change {change} was edited after approval; approve again"
