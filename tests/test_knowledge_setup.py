import json

import pytest
from conftest import fake_tool

from ultra_flow import commands, config_set


@pytest.fixture
def home(tmp_path, monkeypatch):
    for key in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(key, str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / ".config"))
    for key in ("CLAUDE_CONFIG_DIR", "GIGACODE_HOME", "CODEX_HOME", "QWEN_HOME", "ULTRA_FLOW"):
        monkeypatch.delenv(key, raising=False)
    (tmp_path / "repo/.ultra_flow").mkdir(parents=True)
    monkeypatch.chdir(tmp_path / "repo")
    return tmp_path


@pytest.fixture
def uf(home, capsys):
    def call(*args):
        result = commands.main(list(args))
        output = capsys.readouterr()
        assert result == 0 or args[0] == "doctor" and result == 1, output.err
        return output.out
    return call


def test_detect_only_lists_names_and_configured_roots(home, uf):
    vault = home / "notes/team/wiki"
    (vault / ".obsidian").mkdir(parents=True)
    (home / "private/.obsidian").mkdir(parents=True)
    (home / "wiki").mkdir()
    (home / ".config/ultra_flow").mkdir(parents=True)
    (home / ".config/ultra_flow/config.toml").write_text('locate.roots = ["~/notes"]\nokf_path = "~/wiki"\n')
    (home / ".claude").mkdir()
    (home / ".claude/settings.json").write_text('{"mcpServers":{"wiki":{"token":"secret"},"context7":{}}}')
    (home / ".gigacode").mkdir()
    (home / ".gigacode/settings.json").write_text("bad json")
    (home / ".codex").mkdir()
    (home / ".codex/config.toml").write_text("[mcp_servers.docs]\n[mcp_servers.disabled]\nenabled=false\n")
    found = json.loads(uf("knowledge", "detect", "--json"))
    assert found == {"vaults": [str(vault)], "mcp_servers": ["context7", "docs", "wiki"],
                     "context7": True, "okf_path": str(home / "wiki")}
    text = uf("knowledge", "detect")
    assert str(vault) in text and "docs" in text and "secret" not in text


def test_cli_and_interview_roots(home, uf, monkeypatch):
    uf("profile", "set", "repositories.roots", '["~/notes"]')
    (home / "notes/.obsidian").mkdir(parents=True)
    fake_tool(home / "bin/ctx7", "raise SystemExit(1)")
    monkeypatch.setenv("PATH", str(home / "bin"))
    found = json.loads(uf("knowledge", "detect", "--json"))
    assert found["context7"] and found["vaults"] == [str(home / "notes")]


def test_choices_use_provider_keys_and_approval(home, uf):
    state = home / "repo/.ultra_flow"
    uf("config", "set", "modules.knowledge-mcp.params.id", "wiki")
    uf("config", "set", "modules.knowledge-mcp.params.spaces", '["Engineering"]')
    uf("config", "set", "--user", "modules.knowledge-obsidian.params.vaults", '["~/Notes"]')
    nonce = config_set.pending(state)["nonce"]
    config_set.approve(state, nonce, f"approve config {nonce}")
    listing = uf("config", "list")
    assert 'modules.knowledge-mcp.params.id = "wiki"\tproject' in listing
    assert 'modules.knowledge-mcp.params.spaces = ["Engineering"]\tproject' in listing
    assert 'modules.knowledge-obsidian.params.vaults = ["~/Notes"]\tuser' in listing


def test_plan_only_reports_missing_enabled_choices(home, uf):
    def missing():
        items = json.loads(uf("doctor", "--plan", "--json"))["items"]
        return {i["id"] for i in items if i["id"].startswith("knowledge-") and i["part"] == "install"}

    (home / "repo/.ultra_flow/config.toml").write_text(
        'modules.knowledge-mcp.params.id = "wiki"\nmodules.knowledge-obsidian.params.vaults = ["~/Notes"]\n')
    assert missing() == {"knowledge-mcp", "knowledge-obsidian"}
    (home / ".gigacode").mkdir()
    (home / ".gigacode/settings.json").write_text('{"mcpServers":{"wiki":{}}}')
    (home / "Notes/.obsidian").mkdir(parents=True)
    assert not missing()
