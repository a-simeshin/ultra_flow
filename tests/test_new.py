import subprocess

import pytest

from ultra_flow import config, modules
from ultra_flow.modules import testing

RULE = '''# /// script
# dependencies = []
# ///
import json
import sys
from pathlib import Path

request = json.load(sys.stdin)
bad = [p for p in request["paths"] if "breaks" in Path(p).read_text()]
print(json.dumps({"verdict": "fail", "reason": f"rule broken in {bad}"} if bad else {"verdict": "pass"}))
'''


@pytest.fixture
def proj(tmp_path, monkeypatch):
    (tmp_path / ".ultra_flow").mkdir()
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    return tmp_path


def uf(proj, *args):
    return subprocess.run(["uf", "-C", str(proj), *args], capture_output=True, text=True, check=False)


def test_scaffold_misses_its_fail_fixture_until_the_rule_is_written(proj):
    assert uf(proj, "new", "module", "no-select-star").returncode == 0
    r = uf(proj, "module", "test", "no-select-star")
    assert r.returncode == 1 and "fixtures/fail: expected fail, got pass" in r.stdout
    (proj / ".ultra_flow/config.toml").write_text('[modules.no-select-star]\nmode = "block"\n')
    assert uf(proj, "config", "get", "modules.no-select-star.mode").stdout.startswith("warn\tproject; block refused until uf module test")
    (proj / ".ultra_flow/modules/no-select-star/check.py").write_text(RULE)
    assert uf(proj, "config", "get", "modules.no-select-star.mode").stdout.startswith("warn"), "a stale pass does not count"
    r = uf(proj, "module", "test", "no-select-star")
    assert r.returncode == 0, r.stdout
    assert uf(proj, "config", "get", "modules.no-select-star.mode").stdout == "block\tproject\n"
    (proj / ".ultra_flow/modules/no-select-star/check.py").write_text(RULE + "\n")
    assert uf(proj, "config", "get", "modules.no-select-star.mode").stdout.startswith("warn"), "editing the module voids its pass"


@pytest.mark.parametrize("m", [m for m in modules.discover().values() if m.kind == "gate"], ids=lambda m: m.id)
def test_builtin_modules_pass_their_fixtures(m):
    assert testing.run(m) == []


def test_profile_scaffold_loads_as_a_layer(proj):
    assert uf(proj, "new", "profile", "data-mart").returncode == 0
    root = proj / ".ultra_flow/profiles/data-mart"
    assert (root / "knowledge").is_dir() and (root / "fixtures/fail/request.json").is_file()
    (proj / ".ultra_flow/config.toml").write_text('profile = "data-mart"\n')
    assert config.load(proj / ".ultra_flow")["profile"] == ("data-mart", "project")


@pytest.mark.parametrize("name", ["Bad", "../x", "-x"])
def test_bad_names_are_refused(proj, name):
    assert uf(proj, "new", "module", name).returncode != 0
