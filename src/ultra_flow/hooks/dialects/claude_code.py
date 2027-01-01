"""Claude Code hook JSON. GigaCode reuses it: its format is Claude Code compatible."""

from ultra_flow import runtimes
from ultra_flow.hooks.event import Event, Verdict

KINDS = {
    "SessionStart": "session_start", "UserPromptSubmit": "prompt", "PreToolUse": "pre_tool", "PostToolUse": "post_tool",
    "Stop": "stop", "SubagentStop": "stop", "CwdChanged": "cwd_changed", "UserPromptExpansion": "prompt_expansion",
}
RUNTIME = "claude-code"
# Fields uf reads from each hook input; a runtime update that drops or retypes one blinds the gate.
REQUIRED: dict[str, dict[str, type]] = {
    "PreToolUse": {"tool_name": str, "tool_input": dict, "cwd": str},
    "PostToolUse": {"tool_name": str, "cwd": str},
    "UserPromptSubmit": {"prompt": str, "cwd": str},
    "UserPromptExpansion": {"command_name": str, "cwd": str},
    "CwdChanged": {"old_cwd": str, "new_cwd": str},
    "SessionStart": {"session_id": str, "cwd": str},
    "Stop": {"session_id": str, "cwd": str},
}


def agent(payload: dict) -> str:
    return "sub" if payload.get("agent_id") else "main"


def parse(name: str, payload: dict, runtime: str = RUNTIME, agent_of=agent) -> Event:
    descriptor = runtimes.load(runtime)
    tool_map, stop = descriptor["tool_map"], descriptor.get("stop", {})
    native = payload.get("tool_name")
    return Event(
        kind=KINDS[name],
        runtime=runtime,
        tool=tool_map.get(native) if native else None,
        input=payload.get("tool_input") or {},
        agent=agent_of(payload),
        source=payload.get("source"),
        cwd=payload.get("cwd") or ".",
        session_id=payload.get("session_id"),
        prompt_id=payload.get("prompt_id"),
        prompt=payload.get("prompt"),
        message=payload.get(stop["message"]) if "message" in stop else None,
        continued=bool(payload.get(stop["continued"])) if "continued" in stop else False,
        raw=payload,
    )


def render(name: str, verdicts: list[Verdict]) -> dict | None:
    denies = [v.reason for v in verdicts if v.decision == "deny"]
    if denies and name == "PreToolUse":
        return {"hookSpecificOutput": {"hookEventName": name, "permissionDecision": "deny", "permissionDecisionReason": "\n".join(denies)}}
    if denies and name == "UserPromptExpansion":
        return {"decision": "block", "reason": "\n".join(denies)}
    blocks = [v.reason for v in verdicts if v.decision == "block"]
    if blocks and name == "Stop":
        return {"decision": "block", "reason": "\n".join(blocks)}
    context = "\n".join(v.context for v in verdicts if v.decision == "context" and v.context)
    if context and name in ("SessionStart", "UserPromptSubmit", "UserPromptExpansion", "PreToolUse", "PostToolUse"):
        return {"hookSpecificOutput": {"hookEventName": name, "additionalContext": context}}
    return None
