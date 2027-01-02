"""Gemini shares the Claude input fields but uses top-level deny for tools and retries."""

from ultra_flow.hooks.dialects import claude_code

EVENTS = {
    "SessionStart": "SessionStart", "BeforeAgent": "UserPromptSubmit",
    "BeforeTool": "PreToolUse", "AfterTool": "PostToolUse", "AfterAgent": "Stop",
}
KINDS = {name: claude_code.KINDS[event] for name, event in EVENTS.items()}
REQUIRED = {name: claude_code.REQUIRED[event] for name, event in EVENTS.items()}


def parse(name: str, payload: dict):
    event = claude_code.parse(EVENTS[name], payload, runtime="gemini", agent_of=lambda _: "unknown")
    if event.tool == "skill":
        event.input = {"skill": event.input.get("name")}
    return event


def render(name: str, verdicts: list):
    decision = {"BeforeTool": "deny", "AfterAgent": "block"}.get(name)
    reasons = [v.reason for v in verdicts if v.decision == decision]
    if reasons:
        return {"decision": "deny", "reason": "\n".join(reasons)}
    if name in ("SessionStart", "BeforeAgent", "AfterTool"):
        out = claude_code.render(EVENTS[name], verdicts)
        if out:
            out["hookSpecificOutput"]["hookEventName"] = name
        return out
    return None
