import subprocess
import tomllib

import pytest
from test_hook import event, run

from ultra_flow import config_set, modules

PROMPT = "claude-code-S1-UserPromptSubmit-prompt.json"


@pytest.fixture
def proj(tmp, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp / "xdg"))
    return tmp


def uf(tmp, *args):
    return subprocess.run(["uf", "-C", str(tmp / "proj"), "config", *args], capture_output=True, text=True, check=False)


def project_config(tmp):
    path = tmp / "proj/.ultra_flow/config.toml"
    return tomllib.loads(path.read_text()) if path.exists() else {}


def typed(tmp, text):
    out = run("claude-code", "UserPromptSubmit", event(PROMPT, tmp) | {"prompt": text})
    return (out or {}).get("hookSpecificOutput", {}).get("additionalContext", "")


def test_relaxation_waits_for_the_typed_phrase(proj):
    r = uf(proj, "set", "modules.scope.mode", "warn")
    assert r.returncode == 0 and "approve config" in r.stdout
    assert project_config(proj) == {}
    nonce = config_set.pending(proj / "proj/.ultra_flow")["nonce"]
    assert "APPROVED config" in typed(proj, f"approve config {nonce}")
    assert project_config(proj) == {"modules": {"scope": {"mode": "warn"}}}
    assert config_set.pending(proj / "proj/.ultra_flow") is None
    assert "Weakened guarantees: scope warn" in uf(proj, "list").stdout


def test_wrong_nonce_applies_nothing(proj):
    uf(proj, "set", "modules.scope.mode", "off")
    nonce = config_set.pending(proj / "proj/.ultra_flow")["nonce"]
    other = "0000" if nonce != "0000" else "ffff"
    assert "no pending configuration change" in typed(proj, f"approve config {other}")
    assert project_config(proj) == {}


def test_tightening_applies_at_once(proj):
    (proj / "proj/.ultra_flow/config.toml").write_text('[modules.scope]\nmode = "warn"\n')
    r = uf(proj, "set", "modules.scope.mode", "block")
    assert r.returncode == 0 and "tightening" in r.stdout
    assert project_config(proj) == {"modules": {"scope": {"mode": "block"}}}
    assert config_set.pending(proj / "proj/.ultra_flow") is None


def test_apply_without_the_hook_mark_exits_1(proj):
    uf(proj, "set", "modules.scope.mode", "warn")
    nonce = config_set.pending(proj / "proj/.ultra_flow")["nonce"]
    r = uf(proj, "apply", nonce)
    assert r.returncode == 1 and "not approved" in r.stderr
    assert project_config(proj) == {}


def test_with_approval_off_a_relaxation_applies_and_shows(proj):
    (proj / "proj/.ultra_flow/config.toml").write_text('[modules.approval]\nmode = "off"\n')
    r = uf(proj, "set", "modules.scope.mode", "warn")
    assert r.returncode == 0 and "without approval" in r.stdout
    assert project_config(proj)["modules"]["scope"] == {"mode": "warn"}
    assert "Weakened guarantees: approval off, scope warn" in uf(proj, "list").stdout


def test_invalid_values_are_refused(proj):
    assert uf(proj, "set", "modules.scope.mode", "loose").returncode == 1
    assert uf(proj, "set", "modules.nope.mode", "warn").returncode == 1
    assert uf(proj, "set", "modules.protected-state.mode", "warn").returncode == 1


def test_param_direction_comes_from_the_manifest(tmp_path, monkeypatch):
    pkg = tmp_path / "pkg/modules/limits"
    pkg.mkdir(parents=True)
    (pkg / "module.toml").write_text('id = "limits"\ndescription = "d"\nevents = ["pre_tool"]\ncommand = ["true"]\n'
                                     '[params.max_files]\ndefault = 10\nrelax = "up"\n'
                                     '[params.exclude]\ndefault = ["a", "b"]\nrelax = "up"\n')
    monkeypatch.setattr(modules, "builtin_dir", lambda: tmp_path / "pkg/modules")
    m = modules.discover(None)["limits"]
    assert m.params == {"max_files": 10, "exclude": ["a", "b"]} and m.relax == {"max_files": "up", "exclude": "up"}
    t = lambda key, old, new: config_set.tightens(tmp_path, key, old, new)
    assert t("modules.limits.params.max_files", 10, 5) and not t("modules.limits.params.max_files", 10, 20)
    assert t("modules.limits.params.exclude", ["a", "b"], ["a"]) and not t("modules.limits.params.exclude", ["a"], ["a", "c"])
    assert not t("approval.require_nonce", True, False)


def test_writer_round_trips(tmp_path):
    data = {"profile": "py", "approval": {"require_nonce": True}, "modules": {"scope": {"mode": "warn", "params": {"x": ["a"]}}}}
    assert tomllib.loads(config_set._toml(data)) == data
