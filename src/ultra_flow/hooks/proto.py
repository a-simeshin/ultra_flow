"""Prototype of `uf hook`: one dialect per runtime, one gate."""

import hashlib
import json
import sys
from pathlib import Path

WRITE_TOOLS = {
    "claude-code": {"Write", "Edit", "MultiEdit", "NotebookEdit"},
    "gigacode": {"write_file", "edit", "replace", "Write", "Edit"},
}
PATH_KEYS = ("file_path", "path", "notebook_path", "absolute_path")
MARKER_FILE = ".ultra_flow/marker.txt"


def find_project(start: Path) -> Path | None:
    for d in (start, *start.parents):
        if (d / ".ultra_flow").is_dir():
            return d
    return None


def contract_hash(contract: Path) -> str:
    data = json.loads(contract.read_text(encoding="utf-8"))
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def active_change(project: Path) -> Path | None:
    changes = sorted(p.parent for p in (project / ".ultra_flow/changes").glob("*/contract.json"))
    return changes[0] if changes else None


def gate(target: Path) -> str | None:
    project = find_project(target.parent)
    if project is None:
        return None
    change = active_change(project)
    if change is None:
        return "uf: no approved change in this project; groom and approve a change before editing"
    contract = change / "contract.json"
    approval = change / "approval.json"
    if not approval.exists() or json.loads(approval.read_text(encoding="utf-8")).get("hash") != contract_hash(contract):
        return f"uf: change {change.name} is not approved; approve the plan before editing"
    rel = target.resolve().relative_to(project.resolve()).as_posix()
    files = json.loads(contract.read_text(encoding="utf-8"))["files"]
    if rel not in files:
        return f"uf: {rel} is outside Files of change {change.name} ({', '.join(files)})"
    return None


def target_path(tool_input: dict, cwd: str) -> Path | None:
    for key in PATH_KEYS:
        if tool_input.get(key):
            p = Path(tool_input[key])
            return p if p.is_absolute() else Path(cwd) / p
    return None


def pre_tool_use(dialect: str, event: dict) -> dict | None:
    if event.get("tool_name") not in WRITE_TOOLS[dialect]:
        return None
    target = target_path(event.get("tool_input") or {}, event.get("cwd") or ".")
    reason = "uf: cannot find the target path in the hook input" if target is None else gate(target)
    if reason is None:
        return None
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }


def session_context(event: dict) -> dict | None:
    project = find_project(Path(event.get("cwd") or "."))
    if project is None or not (project / MARKER_FILE).exists():
        return None
    marker = (project / MARKER_FILE).read_text(encoding="utf-8").strip()
    return {
        "hookSpecificOutput": {
            "hookEventName": event.get("hook_event_name", "SessionStart"),
            "additionalContext": f"ultra_flow project rules are active. Verification marker: {marker}",
        }
    }


def approve_by_phrase(event: dict) -> dict | None:
    prompt = (event.get("prompt") or "").strip()
    if not prompt:
        return None
    project = find_project(Path(event.get("cwd") or "."))
    change = active_change(project) if project else None
    pending = change / "pending.json" if change else None
    if pending is None or not pending.exists():
        return None
    nonce = json.loads(pending.read_text(encoding="utf-8"))["nonce"]
    if prompt.lower() != f"approve {nonce}".lower():
        return None
    approval = {"hash": contract_hash(change / "contract.json"), "by": "phrase", "session_id": event.get("session_id"), "prompt_id": event.get("prompt_id")}
    (change / "approval.json").write_text(json.dumps(approval) + "\n", encoding="utf-8")
    pending.unlink()
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": f"uf: change {change.name} is approved by the human; building may start."}}


def main() -> int:
    dialect, name = sys.argv[1], sys.argv[2]
    try:
        event = json.loads(sys.stdin.read() or "{}")
        handlers = {"PreToolUse": lambda e: pre_tool_use(dialect, e), "UserPromptSubmit": approve_by_phrase}
        out = handlers.get(name, session_context)(event)
    except Exception as exc:  # noqa: BLE001  fail closed: a broken gate must not let writes through
        if name != "PreToolUse":
            return 0
        out = {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": f"uf: hook failed ({exc.__class__.__name__}: {exc})",
            }
        }
    if out is not None:
        print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
