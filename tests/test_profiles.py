import json
import shutil
import subprocess
from pathlib import Path

import pytest

from ultra_flow import config, profiles

VALID = Path(__file__).parent / "fixtures/profiles/valid"
HINT = 'id = "hint"\ndescription = "d"\nevents = ["pre_tool"]\ncommand = ["true"]\ndefault_mode = "block"\n'


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    monkeypatch.chdir(tmp_path)
    state = tmp_path / ".ultra_flow"
    shutil.copytree(VALID, state / "profiles")
    (state / "modules/hint").mkdir(parents=True)
    (state / "modules/hint/module.toml").write_text(HINT)
    return state


def uf(*args):
    return subprocess.run(["uf", *args], capture_output=True, text=True, check=False)


def test_valid_profile_resolves(state):
    data, sources = profiles.resolve(state, "service")
    assert data["checks"] == {"fast": "make test-fast", "full": "make test"}
    assert sources["checks.fast"] == "profile:service"


@pytest.mark.parametrize(("text", "error"), [
    ('name = "other"\n', "name: expected 'service'"),
    ('product = ""\n', "product:"),
    ("exclude = [1]\n", "exclude: a list of strings"),
    ('[checks]\nslow = "x"\n', "checks:"),
    ('[indicators]\nfiles = ["x"]\n', "indicators:"),
    ('[scope]\nB1 = "src"\n', "scope:"),
    ('extends = "service"\n', "extends cycle"),
    ('extends = "missing"\n', "profile 'missing' not found"),
])
def test_invalid_profiles_are_refused(state, text, error):
    (state / "profiles/service/profile.toml").write_text(text)
    with pytest.raises(profiles.ProfileError, match=error.replace("(", r"\(")):
        profiles.resolve(state, "service")


def test_extends_keeps_the_checks_it_does_not_override(state):
    (state / "profiles/team").mkdir()
    (state / "profiles/team/profile.toml").write_text('extends = "service"\n[checks]\nfast = "just fast"\n')
    data, sources = profiles.resolve(state, "team")
    assert data["checks"] == {"fast": "just fast", "full": "make test"}
    assert (sources["checks.fast"], sources["checks.full"]) == ("profile:team", "profile:service")
    assert data["triggers"] == ["public API", "migration"]


def test_config_list_shows_the_profile_source(state):
    (state / "profiles/team").mkdir()
    (state / "profiles/team/profile.toml").write_text('extends = "service"\n[checks]\nfast = "just fast"\n')
    (state / "config.toml").write_text('profile = "team"\n')
    assert config.load(state)["modules.hint.mode"] == ("warn", "profile:service")
    line = next(s for s in uf("config", "list").stdout.splitlines() if s.startswith("modules.hint.mode"))
    assert line.endswith("profile:service")
    assert config.product(state) == ("software", ["src/**"], ["src/generated/**"])


def test_cli_list_show_and_for(state):
    (state / "config.toml").write_text(
        'profile = "service"\n[[paths]]\npath = "web"\nprofiles = ["frontend"]\n'
        '[[paths]]\npath = "web/docs"\nprofiles = ["docs"]\n')
    assert "service\t" in uf("profile", "list").stdout
    shown = json.loads(uf("profile", "show", "service", "--json").stdout)
    assert shown["checks.full"] == ["make test", "profile:service"]
    assert uf("profile", "for", "web/src/a.ts").stdout == "frontend\n"
    assert uf("profile", "for", "web/docs/a.md").stdout == "docs\n"
    assert uf("profile", "for", "api/main.py").stdout == "service\n"
    assert uf("profile", "show", "nope").returncode == 1
