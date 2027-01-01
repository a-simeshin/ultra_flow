"""Dialects translate a runtime's hook JSON to the canonical event and back."""

from dataclasses import replace
from importlib import import_module

# Other hooks run on the same call and the runtime applies the most restrictive decision: an allow from uf would skip
# the user's prompt, and updatedInput from several hooks is not merged. uf only denies, blocks a stop or adds context.
DECISIONS = {"deny", "block", "context"}
SUB = "stop and report this denial to the orchestrator: "


def get(runtime: str):
    return import_module(f"ultra_flow.hooks.dialects.{runtime.replace('-', '_')}")


def safe(out: dict | None) -> bool:
    spec = (out or {}).get("hookSpecificOutput") or {}
    return spec.get("permissionDecision") in (None, "deny") and "updatedInput" not in spec and "updatedInput" not in (out or {})


def output(dialect, name: str, verdicts: list, agent: str | None) -> dict | None:
    """The one verdict-to-output path: no allow, ask or updatedInput ever leaves uf; subagents report denials."""
    verdicts = [replace(v, reason=SUB + v.reason) if v.decision == "deny" and agent == "sub" else v
                for v in verdicts if v.decision in DECISIONS]
    out = dialect.render(name, verdicts)
    return out if safe(out) else None
