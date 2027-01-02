"""OpenCode V2 plugin events with the plugin location and uf hook name attached."""

from ultra_flow import runtimes
from ultra_flow.hooks.dialects import claude_code
from ultra_flow.hooks.event import Event

render = claude_code.render
KINDS = {"SessionStart": "session_start", "UserPromptSubmit": "prompt", "PreToolUse": "pre_tool", "PostToolUse": "post_tool"}
REQUIRED = {
    "SessionStart": {"sessionID": str, "cwd": str},
    "UserPromptSubmit": {"sessionID": str, "prompt": dict, "cwd": str},
    "PreToolUse": {"tool": str, "input": dict, "cwd": str},
    "PostToolUse": {"tool": str, "input": dict, "cwd": str},
}


def parse(name: str, payload: dict) -> Event:
    tool = runtimes.load("opencode")["tool_map"].get(payload.get("tool"))
    args = payload.get("input", {})
    if tool == "skill":
        args = {**args, "skill": args.get("id")}
    return Event(kind=KINDS[name], runtime="opencode", tool=tool, input=args, cwd=payload["cwd"],
                 session_id=payload.get("sessionID"), prompt_id=payload.get("messageID"),
                 prompt=payload.get("prompt", {}).get("text"), raw=payload)
