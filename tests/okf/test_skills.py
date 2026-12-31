import json
import re

from ultra_flow import config, render

PLUGIN = render.FLOW.parent / "plugins/okf-wiki"


def test_plugin_has_no_personal_paths():
    personal = re.compile(rb"IdeaProjects|[/\\](?:Users|home|root)[/\\]|~[/\\]", re.IGNORECASE)
    for path in PLUGIN.rglob("*"):
        if path.is_file():
            assert not personal.search(path.read_bytes()), path


def test_standalone_skills_match_flow():
    assert json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text())["name"] == "okf-wiki"
    for name in ("read", "write"):
        skill = f"skills/{name}/SKILL.md"
        assert (PLUGIN / skill).read_bytes() == (render.FLOW / skill).read_bytes()


def test_knowledge_user_base_in_user_config(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    path = config.user_file()
    path.parent.mkdir()
    path.write_text(f"[knowledge]\nuser_base = {json.dumps(str(tmp_path))}\n", encoding="utf-8")
    assert config.load(None)["knowledge.user_base"] == (str(tmp_path), "user")
