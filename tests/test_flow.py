import json
import re
from pathlib import Path

import pytest
from test_context import write

from ultra_flow import cli, config, context, init, project, render, state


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


@pytest.fixture
def checkout(tmp, monkeypatch):
    for key in ("HOME", "USERPROFILE", "CODEX_HOME", "HERMES_HOME", "QWEN_HOME"):
        monkeypatch.setenv(key, str(tmp / "home"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp / "config"))
    monkeypatch.chdir(tmp / "proj")
    return project.find(Path.cwd())


def test_knowledge_flow_in_every_adapter(checkout, capsys):
    assert cli.main(["context", "--wiki-status"]) == 0
    note = capsys.readouterr().out.strip()
    assert note == "okf-wiki absent: skipped wiki research and lesson recording."
    assert "B10" not in init._principles(checkout, ["software"])
    for files in render.render_all().values():
        prompt, = [text for path, text in files.items() if path.endswith("knowledge/SKILL.md")]
        assert note in prompt
        assert "uf slot show analyst.research" in prompt and "okf-wiki read skill" in prompt
        assert "page IDs" in prompt and "proposal.md" in prompt
        assert "uf context --task <change>/<task> --budget <n>" in prompt
        assert "only stdout" in prompt and "provenance" in prompt
        assert "DIVERGENCE" in prompt and "human correction" in prompt
        assert "okf-wiki write skill" in prompt and ".ultra_flow/knowledge/" in prompt
        assert "Next block" in prompt and "only after explicit human approval" in prompt


@pytest.mark.parametrize("source", ["skill", "config"])
def test_wiki_detection_matches_setup(checkout, source, capsys):
    if source == "skill":
        skill = checkout.root / ".gigacode/skills/okf-wiki-read/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.touch()
    else:
        config.user_file().parent.mkdir(parents=True)
        config.user_file().write_text('[knowledge]\nuser_base = "~/wiki"\n')
        assert context.roots("user", checkout.state) == [Path.home() / "wiki"]
    assert cli.main(["context", "--wiki-status"]) == 0
    assert capsys.readouterr().out.strip() == "okf-wiki available"
    assert init._principles(checkout, ["software"])["B10"]["enabled"]


def test_change_report_and_builder_share_one_selection(checkout, tmp, monkeypatch, capsys):
    monkeypatch.setattr(context, "BUNDLE", tmp / "bundle")
    contract = checkout.state / "changes/demo-k3f9/contract.json"
    data = state.read_json(contract)
    data["tasks"][0]["tags"] = ["testing"]
    state.write_json(contract, data)
    (checkout.state / "config.toml").write_text("[modules.knowledge-project.params]\nfreshness_days = 1\n")
    tags = "tags: [testing]"
    page = write(checkout.state / "knowledge", "rules.md", tags + "\ntimestamp: 2000-01-01", "Local rule")
    write(context.BUNDLE, "rules.md", tags, "Replaced")
    write(context.BUNDLE, "big.md", tags + "\ntopic: extra", "Overflow" * 1000)
    provide = context.provide

    def offline(layer, request):
        if layer == "user":
            raise OSError("offline")
        return provide(layer, request)

    monkeypatch.setattr(context, "provide", offline)
    args = ["context", "--task", "demo-k3f9/1", "--budget", "256"]
    assert cli.main(args) == 0
    builder, report = capsys.readouterr()
    assert builder == f"[project] {page} (2000-01-01, stale)\nLocal rule\n\n"
    assert "project overrides bundle on testing" in report
    assert "overflow: [bundle]" in report and "big.md" in report
    assert "provider knowledge-user unavailable: offline" in report
    assert f"stale: [project] {page}" in report
    assert cli.main([*args, "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["overrides"] == ["project overrides bundle on testing"]
    assert [item["topic"] for item in result["overflow"]] == ["extra"]
    assert result["unavailable"] == ["provider knowledge-user unavailable: offline"]
    assert result["stale"] == [{"source": "project", "path": str(page)}]
