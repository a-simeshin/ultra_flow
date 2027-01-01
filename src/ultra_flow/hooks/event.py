"""The canonical event every dialect parses into, and the verdict gates return."""

from dataclasses import dataclass, field

KINDS = {"session_start", "prompt", "pre_tool", "post_tool", "stop", "cwd_changed", "prompt_expansion"}
WRITES = {"write", "edit", "multi_edit", "notebook_edit"}


@dataclass
class Event:
    kind: str
    runtime: str
    tool: str | None = None
    input: dict = field(default_factory=dict)
    agent: str = "unknown"
    source: str | None = None
    cwd: str = "."
    session_id: str | None = None
    prompt_id: str | None = None
    prompt: str | None = None
    message: str | None = None  # stop: the last assistant message
    continued: bool = False  # stop: the runtime already continues because of a stop hook
    path_key: str | None = None  # pre_tool: the input key of the written path when the runtime descriptor does not name it
    raw: dict = field(default_factory=dict)


@dataclass
class Verdict:
    decision: str  # "deny", "block" (stop: keep going) or "context"; uf never allows, it stays silent
    reason: str = ""
    context: str = ""


def say(verdict: dict, agent: str) -> str:
    """A blocking module verdict as the deny reason; a subagent gets no `next` command (dialects.output adds the report)."""
    if agent == "sub":
        return verdict["reason"]
    return f"{verdict['reason']}; {verdict['next']}" if verdict.get("next") else verdict["reason"]
