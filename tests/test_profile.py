import json
import subprocess
import sys
import tomllib

import pytest

from ultra_flow import commands, config, config_set, profile_cli


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / ".config"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "Roaming"))
    monkeypatch.chdir(tmp_path)
    return tmp_path / ".config/ultra_flow"


@pytest.fixture
def uf(home, capsys):
    def call(*args, error=False):
        result = commands.main(["profile", *args])
        out = capsys.readouterr()
        assert result == int(error), out.err
        return out.err if error else out.out
    return call


def test_order_resume_and_files(home, uf):
    assert json.loads(uf("next-question")) == {"key": "language.chat", "action": "ask", "default": "en"}
    assert not home.exists()
    config_set._write(home / "config.toml", {"language": {"artifacts": "en"}, "profile": "sample"})
    uf("set", "language", "fr")
    assert json.loads(uf("next-question"))["key"] == "sources.kind"
    uf("set", "sources.kind", '["index","offline"]')
    uf("set", "sources.index", "https://example.org/simple")
    assert json.loads(uf("next-question"))["key"] == "role"
    uf("set", "role", "developer")
    uf("set", "role", "analyst")
    assert json.loads(uf("next-question"))["key"] == "tasks"
    assert config._read(home / "config.toml") == {
        "profile": "sample", "language": {"artifacts": "en", "chat": "fr"},
        "sources": {"kind": ["index", "offline"], "index": "https://example.org/simple"},
    }
    assert config._read(home / "profile.toml") == {"role": "analyst"}
    assert 'role = "analyst"' in uf("show")
    assert {f.name for f in home.iterdir()} == {"config.toml", "profile.toml"}


def test_preset_requires_confirmation(home, uf, tmp_path):
    state = tmp_path / ".ultra_flow"
    preset = {"index": "https://example.org", "tap": "corp/tools"}
    config_set._write(state / "config.toml", {"preset": preset})
    uf("set", "language.chat", "en")
    question = json.loads(uf("next-question"))
    assert question["key"] == "sources.kind" and question["action"] == "confirm"
    assert question["preset"] == preset
    assert "sources" not in config._read(config.user_file())
    assert config.load(state)["preset.tap"] == ("corp/tools", "project")


def test_only_explicit_consent(home, uf, tmp_path):
    state = tmp_path / ".ultra_flow"
    config_set._write(state / "config.toml", {"network": {"telemetry": True}, "preset": {"telemetry": True}})
    assert config.load(state)["network.telemetry"] == (False, "default")
    assert json.loads(uf("show", "--json")) == {"network.telemetry": False}
    for key, raw in [("network", "{telemetry=true}"), ("network.telemetry", "true")]:
        with pytest.raises(config.ConfigError, match="profile set"):
            config_set.set_value(state, key, raw, user=True)
    for raw in ("yes", "1", "default", "True", "preselect"):
        assert "true or false" in uf("set", "network.telemetry", raw, error=True)
    uf("set", "network.context7", "true")
    uf("set", "network.update_check", "false")
    assert config._read(config.user_file())["network"] == {"context7": True, "update_check": False}
    uf("set", "network.telemetry", "true")
    assert config.load(state)["network.telemetry"] == (True, "user")
    assert config.load(state, project_only=True)["network.telemetry"] == (False, "default")
    uf("set", "network.telemetry", "false")
    assert config.load(state)["network.telemetry"] == (False, "user")


def test_interview_and_team_proposal(home, uf, tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q"], check=True)
    subprocess.run(["git", "remote", "add", "origin", "git@gitlab.example.com:org/repo.git"], check=True)
    monkeypatch.setattr(profile_cli.shutil, "which", lambda exe: exe if exe in ("git", "brew", "claude") else None)
    detected = {"env.os": profile_cli.platform.system(), "repositories.forge": "gitlab",
                "tools.runtimes": ["claude-code"], "env.package_managers": ["brew"]}
    answers = {"sources.kind": "public", "env.admin": "it", "team.mode": "team", "update.mode": "manual",
               "tasks": '["fixes","docs"]', "shell": "bash", "repositories.roots": '["~/work"]'}
    keys = list(profile_cli.QUESTIONS)
    assert list(dict.fromkeys(k.split(".")[0] for k in keys)) == [
        "language", "sources", "role", "tasks", "repositories", "tools", "env", "team", "update", "network",
    ]
    if sys.platform == "win32":
        keys.append("shell")
    for key in keys:
        q = json.loads(uf("next-question"))
        assert q["key"] == key
        if key in detected:
            assert q["action"] == "confirm" and q["detected"] == detected[key]
        if key.startswith("network."):
            assert q["action"] == "ask" and "default" not in q and "detected" not in q
        uf("set", key, answers.get(key, "false" if key.startswith("network.") else "example"))
    assert json.loads(uf("next-question")) == {"action": "done"}
    assert json.loads(uf("show", "--json"))["tasks"] == ["fixes", "docs"]
    assert config.load(None)["env.admin"] == ("it", "user")
    profile = config._read(home / "profile.toml")
    assert profile["repositories"]["roots"] == ["~/work"]
    assert profile["env"].keys() == {"os", "proxy", "corporate_ca", "network_limits"}
    assert tomllib.loads(uf("team-proposal")) == {"team": profile["team"]}
    assert not (tmp_path / ".ultra_flow").exists()
    uf("set", "team.mode", "alone")
    assert tomllib.loads(uf("team-proposal")) == {"team": {"mode": "alone"}}


def test_windows(home, uf, monkeypatch, tmp_path):
    monkeypatch.delenv("XDG_CONFIG_HOME")
    monkeypatch.setattr(sys, "platform", "win32")
    calls = []
    monkeypatch.setattr(profile_cli.shutil, "which", lambda exe: calls.append(exe) or exe == "pwsh.exe")
    q = profile_cli._next(tmp_path, dict.fromkeys(profile_cli.QUESTIONS))
    assert q["key"] == "shell" and q["default"] == "powershell"
    assert calls == ["bash.exe", "pwsh.exe"]
    uf("set", "shell", "bash")
    uf("set", "role", "developer")
    assert config._read(tmp_path / "Roaming/ultra_flow/config.toml") == {"shell": "bash"}
    assert config._read(tmp_path / "Roaming/ultra_flow/profile.toml") == {"role": "developer"}


def test_invalid_answers_create_nothing(home, uf):
    for key, raw in [("sources.kind", "unknown"), ("sources.kind", "[]"), ("tasks", "[1]"),
                     ("env.admin", "maybe"), ("update.mode", "never"), ("shell", "zsh"), ("profile", "sample")]:
        assert key in uf("set", key, raw, error=True)
    assert not home.exists()


def test_config_key_cannot_inject_consent(home, tmp_path):
    state = tmp_path / ".ultra_flow"
    config_set._write(state / "config.toml", {"modules": {"approval": {"mode": "off"}}})
    config_set.set_value(state, "env.foo = 1\n[network]\ntelemetry", "true", user=True)
    assert config.load(state)["network.telemetry"] == (False, "default")
