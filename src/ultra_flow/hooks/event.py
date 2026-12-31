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
    raw: dict = field(default_factory=dict)


@dataclass
class Verdict:
    decision: str  # "deny" or "context"; uf never allows, it stays silent
    reason: str = ""
    context: str = ""
