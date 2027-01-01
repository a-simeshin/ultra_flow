import json
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest
from test_init_apply import approve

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


def test_detect_per_path_and_propose(state, tmp_path):
    subprocess.run(["git", "init", "-q"], check=True)
    for path in ("warehouse/dbt_project.yml", "web/package.json", "node_modules/ignored/package.json"):
        file = Path(path)
        file.parent.mkdir(parents=True)
        file.write_text("{}")
    expected = {"warehouse": ["data"], "web": ["software"]}
    assert json.loads(uf("profile", "detect", "--json").stdout) == expected
    assert uf("profile", "detect").stdout.splitlines() == ["warehouse\tdata", "web\tsoftware"]

    (state / "profiles/team").mkdir()
    (state / "profiles/team/profile.toml").write_text('extends = "service"\n[indicators]\nglobs = ["warehouse/*.sql"]\n')
    Path("warehouse/model.sql").touch()
    Path("web/requirements.txt").write_text("fastapi>=1\n")
    expected = {"warehouse": ["data", "team"], "web": ["service", "software", "team"]}
    assert json.loads(uf("profile", "detect", "--json").stdout) == expected
    assert uf("profile", "set", "role", "Data engineer").returncode == 0
    Path("web/ports").mkdir()
    Path("tests/unit").mkdir(parents=True)
    result = uf("init", "--propose")
    assert result.returncode == 0, result.stderr
    proposal = tomllib.loads((state / "setup.proposed.toml").read_text())
    assert {p["path"]: p["profiles"] for p in proposal["paths"]} == expected
    defaults = proposal["role_defaults"]
    assert defaults["role"] == "data-engineer"
    assert defaults["profiles"] == ["data"] and "dbt" in defaults["stacks"]
    assert defaults["settings"]["exclude"] == ["seeds/**", "target/**"]
    assert not (state / "config.toml").exists()
    approve(state.parent, tmp_path)
    applied = uf("init", "--apply")
    assert applied.returncode == 0, applied.stderr
    assert profiles.for_file(state, "web/main.py") == expected["web"]
    settings = tomllib.loads((state / "principles.toml").read_text())
    assert settings["layers"]["ports"] == ["web/ports/**"]
    assert settings["tests"]["fast_command"] == "pytest tests/unit"


def test_role_supplies_fallback_only_for_setup(state):
    subprocess.run(["git", "init", "-q"], check=True)
    assert uf("profile", "set", "role", "technical-writer").returncode == 0
    assert json.loads(uf("profile", "detect", "--json").stdout) == {}
    result = uf("init", "--propose")
    assert result.returncode == 0, result.stderr
    proposal = tomllib.loads((state / "setup.proposed.toml").read_text())
    assert proposal["profiles"] == ["docs"]
    assert proposal["paths"][0]["profiles"] == ["docs"]


def test_every_delivery_role_has_defaults():
    roles = tomllib.loads((Path(profiles.__file__).parent / "bundle/roles.toml").read_text())
    expected = {
        "data-engineer": "data", "ml-engineer": "ml", "data-scientist": "analytics", "manual-tester": "qa",
        "test-automation-engineer": "software", "product-owner": "product", "business-analyst": "product",
        "designer": "ui", "markup-developer": "ui", "devops-sre": "infra", "technical-writer": "docs",
        "architect": "architecture", "system-analyst": "software", "developer": "software",
    }
    for role, profile in expected.items():
        assert roles[role]["profiles"] == [profile]
        assert isinstance(roles[role]["stacks"], list)
        assert roles[role]["settings"]
