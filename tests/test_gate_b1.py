import json
import subprocess

import pytest
from test_b1_count import commit, git

from ultra_flow import modules
from ultra_flow.contract import openspec
from ultra_flow.modules import testing
from ultra_flow.principles.registry import PRINCIPLES

CHANGE = "demo-k3f9"


@pytest.fixture
def repo(tmp, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp / "home"))
    root = tmp / "proj"
    git(root, "init", "-q")
    git(root, "config", "user.name", "Test")
    git(root, "config", "user.email", "test@example.org")
    commit(root)
    return root


def uf(repo, *args):
    return subprocess.run(["uf", "-C", str(repo), *args], capture_output=True, text=True, check=False)


def estimates(repo, *values):
    path = repo / ".ultra_flow/changes" / CHANGE / "contract.json"
    contract = json.loads(path.read_text())
    contract["tasks"] = [dict(contract["tasks"][0], id=str(i), estimate_lines=n) for i, n in enumerate(values)]
    path.write_text(json.dumps(contract))


@pytest.mark.parametrize("count", [200, 201])
def test_build_boundary(repo, count):
    (repo / "src/allowed.txt").write_text("product\n" * count)
    result = uf(repo, "scope", CHANGE)
    if count == 200:
        assert result.returncode == 0 and "escalate: no" in result.stdout
    else:
        assert result.returncode == 1 and "ESCALATE: B1" in result.stdout
        assert "src/allowed.txt: 201" in result.stdout and "limit 200" in result.stdout


def test_plan_sums_tasks_before_approval(repo):
    estimates(repo, 100, 100)
    assert uf(repo, "lint", CHANGE).returncode == 0
    estimates(repo, 100, 101)
    result = uf(repo, "approve", "--request", CHANGE)
    assert result.returncode == 1 and "DECOMPOSE: B1 201" in result.stderr and "200" in result.stderr


def test_only_principles_can_set_limit(repo):
    (repo / ".ultra_flow/classes.toml").write_text("[b1]\nlimit = 999\n")
    (repo / ".ultra_flow/principles.toml").write_text("[b1]\nlimit = 10\n")
    estimates(repo, 11)
    (repo / "src/allowed.txt").write_text("x\n" * 11)
    assert "DECOMPOSE: B1 11" in uf(repo, "lint", CHANGE).stderr
    assert "ESCALATE: B1 11" in uf(repo, "scope", CHANGE).stdout


@pytest.mark.parametrize("value", [-1, True, 1.5, "12"])
def test_invalid_estimate(repo, value):
    estimates(repo, value)
    assert "estimate_lines" in uf(repo, "contract", "check", CHANGE).stdout


def test_openspec_estimate(repo):
    path = repo / "tasks.md"
    path.write_text("- [ ] 1 Build\n  - EstimateLines: 201\n")
    assert openspec.tasks(path)[0]["estimate_lines"] == 201


def test_b1_module():
    module = modules.discover()["b1"]
    assert module.default_mode == next(p.default_mode for p in PRINCIPLES if p.id == "B1")
    assert testing.run(module) == []


@pytest.mark.parametrize("mode", ["off", "warn"])
def test_nonblocking_modes(repo, mode):
    (repo / ".ultra_flow/config.toml").write_text(f'[modules.b1]\nmode = "{mode}"\n')
    estimates(repo, 201)
    assert uf(repo, "lint", CHANGE).returncode == 0
    report = modules.report_path(repo / ".ultra_flow", CHANGE)
    if mode == "warn":
        assert json.loads(report.read_text())["action"] == "DECOMPOSE"
    else:
        assert not report.exists()
