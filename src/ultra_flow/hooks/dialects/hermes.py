"""Hermes Python plugin callback arguments and native directives."""

from ultra_flow import runtimes
from ultra_flow.hooks.event import Event, Verdict

KINDS = {"pre_tool_call": "pre_tool", "pre_llm_call": "prompt"}
REQUIRED = {
    "pre_tool_call": {"tool_name": str, "args": dict, "cwd": str},
    "pre_llm_call": {"user_message": str, "session_id": str, "cwd": str},
}


def parse(name: str, payload: dict) -> Event:
    tool = runtimes.load("hermes")["tool_map"].get(payload.get("tool_name"))
    args = payload.get("args", {})
    if tool == "skill":
        args = {**args, "skill": args.get("name")}
    if tool == "edit" and "patch" in args:
        # V4A can move or edit several files. Never authorize the batch from a single path.
        args = {}
    return Event(KINDS[name], "hermes", tool=tool, input=args, cwd=payload["cwd"],
                 agent="sub" if payload.get("parent_session_id") else "unknown",
                 session_id=payload.get("session_id"), prompt_id=payload.get("turn_id"),
                 prompt=payload.get("user_message"), raw=payload)


def render(name: str, verdicts: list[Verdict]) -> dict | None:
    if denies := [v.reason or "uf denied this action" for v in verdicts if v.decision == "deny"]:
        return {"action": "block", "message": "\n".join(denies)}
    context = "\n\n".join(v.context for v in verdicts if v.decision == "context" and v.context)
    return {"context": context} if context and name == "pre_llm_call" else None
