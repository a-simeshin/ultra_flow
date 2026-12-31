import re

from ultra_flow import render


def test_agents_have_no_fixed_model():
    for path in (render.FLOW / "agents").rglob("*.md"):
        _, header, _ = path.read_text(encoding="utf-8").split("---", 2)
        assert not re.search(r"^\s*model\s*:", header, re.MULTILINE), path


def test_plan_reviewer_is_read_only_in_both_adapters():
    adapters = render.render_all()
    for runtime, read, name in (("claude-code", "Read", "plan-reviewer"), ("gigacode", "read_file", "uf-plan-reviewer")):
        agent = adapters[runtime][f"agents/{name}.md"]
        assert f'tools: ["{read}"]' in agent.split("---", 2)[1]
        assert f"`{read}`" in agent
        assert "{{USER_LANGUAGE}}" in agent
