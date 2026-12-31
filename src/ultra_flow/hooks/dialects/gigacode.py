"""GigaCode (a qwen-code fork) sends Claude Code compatible hook JSON with its own tool names."""

from ultra_flow.hooks.dialects import claude_code

KINDS = claude_code.KINDS
REQUIRED = claude_code.REQUIRED
render = claude_code.render


def parse(name: str, payload: dict):
    # ponytail: no verified subagent field yet, E7 checks one
    return claude_code.parse(name, payload, runtime="gigacode", agent_of=lambda _: "unknown")
