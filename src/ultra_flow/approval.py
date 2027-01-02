"""Approval requests and records in .ultra_flow/changes/<name>/approval.json, bound to plan and config."""

import hashlib
import json
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from ultra_flow import config, journal, state, visual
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
    plan, cfg, rules, review = plan_of(state_dir, change), config.config_hash(state_dir), _principles(state_dir), _review(state_dir, change)
    picture = _visual(state_dir, change)
    contract = state.read_json(_change(state_dir, change) / "contract.json")
    waived = ",".join(sorted(contract.get("knowledge_exceptions", [])))  # a manual contract.json edit has no plan hash
    classes = _classes(state_dir)
    # no principles.toml, classes.toml, review.md or visual.html: the hash stays as before
    text = (f"{plan}\n{cfg}" + (f"\n{rules}" if rules else "") + (f"\nclasses {classes}" if classes else "") + (f"\nreview {review}" if review else "")
            + (f"\nvisual {picture}" if picture else "") + (f"\nexceptions {waived}" if waived else ""))
    return hashlib.sha256(text.encode()).hexdigest(), cfg


def _classes(state_dir: Path) -> str:
    path = state_dir / "classes.toml"
    return state.content_hash([path]) if path.is_file() else ""  # a lowered floor needs a new approval


def _review(state_dir: Path, change: str) -> str:
    path = _change(state_dir, change) / "review.md"
    return state.content_hash([path]) if path.is_file() else ""  # line endings normalised to LF


def _visual(state_dir: Path, change: str) -> str:
    path = visual.plan_dir(state_dir.parent, change) / "visual.html"
    return state.content_hash([path]) if path.is_file() else ""  # line endings normalised to LF


def _visual_gate(state_dir: Path, change: str) -> dict:
    mode = config.mode(config.load(state_dir), "visual")
    if mode == "off":
        return {}
    v = visual.check(state_dir.parent, change)
    if v["verdict"] == "fail" and mode == "block":
        raise state.StateError(f"{change}: {v['reason']}")
    return {"visual": v["visual"]}


def _review_gate(state_dir: Path, change: str, contract: dict) -> dict:
    """Class S and above need a current PASS review, or an unresolved one handed to the human."""
    cls = contract.get("class", "XS")
    if cls in ("XS", "Research"):
        return {"review": f"skipped ({cls})"}
    from ultra_flow import project
    from ultra_flow.gates import review

    p = project.find(state_dir.parent) or project.Project(state_dir.parent, state_dir)
    s = review.status(p, change)
    if s["verdict"] == "PASS":
        return {"review": "PASS"}
    if s["verdict"] == "unresolved":
        return {"review": "unresolved", "review_findings": [r for r in s["models"] if r["verdict"] == "FAIL"]}
    raise state.StateError(f"{change}: class {cls} needs a PASS plan review before approval (uf review status: {s['verdict']}); "
                           f"run the plan reviewer and uf review record {change}")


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


SETUP = "setup.proposed.toml"
SETUP_PENDING = "runs/setup-pending.json"


def pending_request(digest: str) -> dict:
    return {"schema_version": state.SCHEMA_VERSION, "status": "pending", "hash": digest,
            "nonce": os.urandom(2).hex(), "requested_at": datetime.now(UTC).isoformat(timespec="seconds")}


def approve_setup(directory: Path, nonce: str | None, message: str) -> str:
    """Approve the pending setup proposal; nonce None is the user-only /ultra_flow:approve setup command."""
    path = directory / SETUP_PENDING
    request = state.read_json(path) if path.is_file() else {}
    if request.get("status") != "pending" or (nonce is not None and request["nonce"] != nonce.lower()):
        return "uf: no matching pending setup proposal"
    proposal = directory / SETUP
    if not proposal.is_file() or state.content_hash([proposal]) != request["hash"]:
        return "uf: setup proposal changed, run uf init --propose again"
    request.update(status="approved", by="phrase", approver=_git_user(directory.parent), message=message, at=datetime.now(UTC).isoformat(timespec="seconds"))
    state.write_json(path, request)
    return "APPROVED setup: the human approved the proposed settings."


def request(state_dir: Path, change: str) -> dict:
    contract = state.read_json(_change(state_dir, change) / "contract.json")
    problems = model.validate(contract)
    if problems:
        raise state.StateError(f"{change}: contract is invalid: {'; '.join(problems)}")
    gate = _review_gate(state_dir, change, contract) | _visual_gate(state_dir, change)
    h, cfg = approval_hash(state_dir, change)
    data = {**pending_request(h), "config_hash": cfg, "principles_hash": _principles(state_dir), "classes_hash": _classes(state_dir),
            "review_hash": _review(state_dir, change), "visual_hash": _visual(state_dir, change), **gate}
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
            "principles_hash": _principles(state_dir), "classes_hash": _classes(state_dir), "review_hash": _review(state_dir, change),
            "visual_hash": _visual(state_dir, change), **({"visual": pending["visual"]} if "visual" in pending else {}),
            "approver": _git_user(state_dir.parent), "branch": _git_branch(state_dir.parent), "message": message, "session": session, "prompt": prompt,
            "requested_at": pending.get("requested_at"), "at": datetime.now(UTC).isoformat(timespec="seconds")}
    if by == "auto":
        data["authorized_by"] = message  # the human message that enabled autonomous mode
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
    if _classes(state_dir) != a.get("classes_hash", ""):
        return f"change {change} is not approved: classes.toml changed after approval; approve again"
    if _review(state_dir, change) != a.get("review_hash", ""):
        return f"change {change} is not approved: review.md changed after approval; approve again"
    if _visual(state_dir, change) != a.get("visual_hash", ""):
        return f"change {change} is not approved: visual.html changed after approval; approve again"
    if cfg != a.get("config_hash"):
        return f"change {change}: configuration changed after approval; approve again"
    return f"change {change} was edited after approval; approve again"
