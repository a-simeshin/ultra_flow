import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ultra_flow import render

GOLDEN = Path(__file__).parent / "golden"


@pytest.mark.parametrize("runtime", sorted(render.FORMATTERS))
def test_golden_tree(runtime):
    files = render.render_all()[runtime]
    got = "".join(f"{hashlib.sha256(t.encode()).hexdigest()}  {rel}\n" for rel, t in sorted(files.items()))
    assert got == (GOLDEN / f"{runtime}.txt").read_text(), "regenerate tests/golden after an intended adapter change"


def test_committed_adapters_match_flow():
    r = subprocess.run(["uf", "build-adapters", "--check"], capture_output=True, text=True, check=False)
    assert r.returncode == 0, r.stdout


def test_one_byte_drift_is_named(tmp_path):
    shutil.copytree(render.adapters_dir(), tmp_path / "adapters")
    hooks = tmp_path / "adapters/claude-code/hooks/hooks.json"
    hooks.write_bytes(hooks.read_bytes().replace(b'"uf"', b'"uF"', 1))
    (tmp_path / "adapters/gigacode/stale.json").write_text("{}")
    assert render.drift(tmp_path / "adapters", render.render_all()) == ["claude-code/hooks/hooks.json", "gigacode/stale.json"]
    render.write(tmp_path / "adapters", render.render_all())
    assert render.drift(tmp_path / "adapters", render.render_all()) == []


def test_claude_code_hooks_are_exec_form_with_timeouts():
    text = render.render_all()["claude-code"]["hooks/hooks.json"]
    assert "python3" not in text and "@UF@" not in text
    groups = [g for gs in json.loads(text)["hooks"].values() for g in gs]
    assert all(h["timeout"] and h["command"] == "uf" for g in groups for h in g["hooks"])
    pre = json.loads(text)["hooks"]["PreToolUse"][0]
    assert pre["matcher"] == "Write|Edit|MultiEdit|NotebookEdit|Skill|ExitPlanMode" and pre["hooks"][0]["onFailure"] == "block"


def test_gigacode_hooks_carry_a_timeout_in_milliseconds():
    hooks = json.loads(render.render_all()["gigacode"]["settings.json"])["hooks"]
    assert all(h["timeout"] >= 1000 for gs in hooks.values() for g in gs for h in g["hooks"])


def test_approve_command_is_user_invoked_only():
    text = render.render_all()["claude-code"]["commands/approve.md"]
    assert "disable-model-invocation: true" in text and "{{" not in text and "/ultra_flow:approve" in text


@pytest.mark.parametrize(("runtime", "prefix"), [("claude-code", "ultra_flow:"), ("gigacode", "uf-"), ("opencode", "uf-")])
def test_adapter_names_are_prefixed(runtime, prefix):
    root = render.adapters_dir() / runtime
    manifest = root / ".claude-plugin/plugin.json"
    namespace = json.loads(manifest.read_text())["name"] + ":" if manifest.exists() else ""
    for kind in ("commands", "skills", "agents"):
        for path in (root / kind).rglob("*.md"):
            if kind == "skills" and path.name != "SKILL.md":
                continue
            local = path.parent.name if kind == "skills" else path.stem
            text = path.read_text(encoding="utf-8")
            assert (namespace + local).startswith(prefix), path
            assert not (namespace + local).removeprefix(prefix).startswith(("uf-", "ultra_flow:")), path
            header = text.split("---", 2)[1] if text.startswith("---") else ""
            name = re.search(r"^name:\s*(.+)$", header, re.MULTILINE)
            if name or kind != "commands":
                assert name and name[1].strip("\"'") == local, path
            assert "{{CMD:" not in text, path


def test_skill_and_command_names(tmp_path):
    shutil.copytree(render.FLOW, tmp_path / "flow")
    skill = tmp_path / "flow/skills/example/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("---\nname: example\n---\nRun {{CMD:next}}.")
    adapters = render.render_all(tmp_path / "flow")
    assert adapters["claude-code"]["skills/example/SKILL.md"] == "---\nname: example\n---\nRun /ultra_flow:next."
    assert adapters["gigacode"]["skills/uf-example/SKILL.md"] == "---\nname: uf-example\n---\nRun /uf-next."


def test_gates_do_not_reference_agent_names():
    names = {path.stem for path in (render.FLOW / "agents").glob("*.md")} | {"builder", "validator"}
    agents = "|".join(map(re.escape, sorted(names)))
    pattern = re.compile(rf"""['"](?:ultra_flow:|uf-)?(?:{agents})['"]|\b(?:subagent_type|agent_type|agent_name)\b""")
    for path in render.adapters_dir().parents[1].rglob("*.py"):
        assert not pattern.search(path.read_text(encoding="utf-8")), path


def test_shipped_mcp_edit_tools_join_the_write_matcher(monkeypatch):
    from ultra_flow import coexist, runtimes
    from ultra_flow.render import claude_code, load_flow

    monkeypatch.setattr(coexist, "shipped", lambda: Path(__file__).parent / "fixtures/coexist/example/.ultra_flow/coexist")
    hooks = json.loads(claude_code(runtimes.load("claude-code"), load_flow())["hooks/hooks.json"])["hooks"]
    assert hooks["PreToolUse"][0]["matcher"] == "Write|Edit|MultiEdit|NotebookEdit|Skill|ExitPlanMode|mcp__example__write_note"


def test_opencode_subagents_use_markdown_permissions():
    files = render.render_all()["opencode"]
    for path, text in files.items():
        if path.startswith("agents/"):
            assert "mode: subagent" in text.split("---", 2)[1]
    header = files["agents/uf-plan-reviewer.md"].split("---", 2)[1]
    assert 'permission:\n  "*": deny\n  read: allow' in header
