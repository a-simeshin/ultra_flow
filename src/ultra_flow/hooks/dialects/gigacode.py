"""GigaCode (a qwen-code fork) sends Claude Code compatible hook JSON with its own tool names."""

from ultra_flow.hooks.dialects import claude_code

KINDS = claude_code.KINDS
REQUIRED = claude_code.REQUIRED
render = claude_code.render


def parse(name: str, payload: dict, runtime: str = "gigacode"):
    agent_of = claude_code.agent if runtime == "qwen-code" else lambda _: "unknown"
    return claude_code.parse(name, payload, runtime=runtime, agent_of=agent_of)
