import json
import re
import subprocess

import pytest

from ultra_flow import config, modules


@pytest.fixture
def env(tmp_path, monkeypatch):
    pkg = tmp_path / "pkg/modules"
    for mid, core in (("approval", "true"), ("scope", "true"), ("hint", "false")):
        (pkg / mid).mkdir(parents=True)
        (pkg / mid / "module.toml").write_text(
            f'id = "{mid}"\ndescription = "d"\nevents = ["pre_tool"]\ncommand = ["true"]\ncore = {core}\n[params]\nlimit = 1\n')
    monkeypatch.setattr(modules, "builtin_dir", lambda: pkg)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    state = tmp_path / "proj/.ultra_flow"
    state.mkdir(parents=True)
    (tmp_path / "xdg/ultra_flow").mkdir(parents=True)
    return tmp_path, state


def write(path, text):
    path.write_text(text)


def test_project_overrides_user(env):
    tmp, state = env
    write(tmp / "xdg/ultra_flow/config.toml", '[modules.hint]\nmode = "warn"\n[modules.hint.params]\nlimit = 5\n')
    write(state / "config.toml", '[modules.hint]\nmode = "off"\n')
    cfg = config.load(state)
    assert cfg["modules.hint.mode"] == ("off", "project")
    assert cfg["modules.hint.params.limit"] == (5, "user")
    assert cfg["modules.scope.mode"] == ("block", "default")


def test_core_module_off_is_shown_as_weakened(env):
    _, state = env
    write(state / "config.toml", '[modules.approval]\nmode = "off"\n')
    assert config.weakened(state, config.load(state)) == "Weakened guarantees: approval off"


def test_project_only_ignores_user_relaxation(env):
    tmp, state = env
    write(tmp / "xdg/ultra_flow/config.toml", '[modules.scope]\nmode = "warn"\n')
    assert config.load(state)["modules.scope.mode"] == ("warn", "user")
    assert config.load(state, project_only=True)["modules.scope.mode"] == ("block", "default")
    assert config.weakened(state, config.load(state, project_only=True)) is None


def test_invalid_mode_names_the_file(env):
    _, state = env
    write(state / "config.toml", '[modules.scope]\nmode = "blok"\n')
    with pytest.raises(config.ConfigError, match=re.escape(str(state / "config.toml"))):
        config.load(state)


@pytest.mark.parametrize("text", ['colour = "red"\n', '[modules.nope]\nmode = "off"\n', '[modules.scope]\nlevel = 1\n'])
def test_unknown_keys_fail(env, text):
    _, state = env
    write(state / "config.toml", text)
    with pytest.raises(config.ConfigError, match="config.toml"):
        config.load(state)


def test_profile_layer_sits_between_default_and_user(env):
    _, state = env
    (state / "profiles/data").mkdir(parents=True)
    write(state / "profiles/data/profile.toml", '[modules.hint]\nmode = "warn"\n')
    write(state / "config.toml", 'profile = "data"\n')
    assert config.load(state)["modules.hint.mode"] == ("warn", "profile:data")


def test_config_hash_follows_the_project_layer_only(env):
    tmp, state = env
    before = config.config_hash(state)
    write(tmp / "xdg/ultra_flow/config.toml", '[modules.scope]\nmode = "warn"\n')
    assert config.config_hash(state) == before
    write(state / "config.toml", '[modules.scope]\nmode = "warn"\n')
    assert config.config_hash(state) != before


def test_cli_reports_project_source(tmp_path):
    state = tmp_path / ".ultra_flow"
    state.mkdir()
    write(state / "config.toml", '[modules.scope]\nmode = "warn"\n')
    out = subprocess.run(["uf", "-C", str(tmp_path), "config", "list", "--json"], capture_output=True, text=True, check=True,
                         env={"PATH": __import__("os").environ["PATH"], "XDG_CONFIG_HOME": str(tmp_path / "none")}).stdout
    data = json.loads(out)
    assert {"key": "modules.scope.mode", "value": "warn", "source": "project"} in data["values"]
    assert data["weakened"] == "Weakened guarantees: scope warn"


def test_review_models_user_layer(env, monkeypatch):
    tmp, state = env
    monkeypatch.setenv("HOME", str(tmp))
    monkeypatch.setenv("UF_RUNTIME", "claude-code")
    write(state / "config.toml", 'review.models = ["opus"]\n')
    write(config.user_file(), 'language.chat = "en"\n')

    def cli(*args, check=True):
        return subprocess.run(["uf", "-C", str(state.parent), "config", *args], capture_output=True, text=True, check=check)

    assert "review.models = []\tdefault" in cli("list").stdout
    models = '["sonnet", "opus"]'
    cli("set", "review.models", models)
    assert f"review.models = {models}\tuser" in cli("list").stdout
    assert "review.models" not in cli("list", "--project-only").stdout
    assert config._read(config.user_file()) == {"language": {"chat": "en"}, "review": {"models": json.loads(models)}}
    for runtime, value, reason in (("claude-code", '["opus", "bogus"]', "bogus"), ("gigacode", models, "unverified"),
                                   ("claude-code", '["sonnet", 1]', "list")):
        result = cli("set", "review.models", value, "--runtime", runtime, check=False)
        assert result.returncode == 1 and reason in result.stderr
        assert f"review.models = {models}\tuser" in cli("list").stdout
    cli("set", "review.models", "[]", "--runtime", "gigacode")
    assert "review.models = []\tuser" in cli("list").stdout


def test_init_review_models(tmp_path, monkeypatch):
    from ultra_flow import commands

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True)
    prompts = []

    def answer(prompt):
        prompts.append(prompt)
        return "opus, sonnet"

    monkeypatch.setattr("builtins.input", answer)
    assert commands.main(["init", "--defaults", "--runtime", "claude-code", "-C", str(tmp_path)]) == 0
    assert "sonnet, opus, haiku" in prompts[0] and "session model" in prompts[0]
    assert config.load(tmp_path / ".ultra_flow")["review.models"] == (["opus", "sonnet"], "user")
    assert "review" not in config._read(tmp_path / ".ultra_flow/config.toml")
