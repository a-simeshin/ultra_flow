import json

import pytest
import test_gate_b1
from test_b1_count import commit, git, write
from test_gate_b1 import CHANGE, uf

from ultra_flow import modules
from ultra_flow.modules import testing
from ultra_flow.principles.registry import PRINCIPLES

repo = test_gate_b1.repo

TEST = "src/example_test.go"
REASON = f"B5: refactoring modifies existing tests: {TEST}"


def plan(repo, file=TEST, **fields):
    path = repo / ".ultra_flow/changes" / CHANGE / "contract.json"
    contract = json.loads(path.read_text())
    contract.update(fields)
    contract["tasks"][0]["files"] = [file]
    path.write_text(json.dumps(contract))


@pytest.fixture
def refactor(repo):
    write(repo, TEST, "original\n")
    write(repo, ".ultra_flow/principles.toml", '[principles.B5]\nenabled = true\nmode = "block"\n')
    plan(repo, skip_specs=True)
    commit(repo)
    return repo


def test_reject_existing_test_edit(refactor):
    write(refactor, TEST, "changed\n")
    result = uf(refactor, "scope", CHANGE)
    assert result.returncode == 1
    assert REASON in result.stdout


def test_deleted_tests_and_contract_base(refactor):
    write(refactor, "tests/a file.py", "one\ntwo\n")
    base = commit(refactor)
    write(refactor, "tests/a file.py", "one\n")
    (refactor / TEST).unlink()
    commit(refactor)
    plan(refactor, base_sha=base)
    write(refactor, "src/allowed.txt", "product\n")
    assert REASON + ", tests/a file.py" in uf(refactor, "scope", CHANGE).stdout


def test_additions_pass(refactor):
    assert uf(refactor, "lint", CHANGE).returncode == 0
    write(refactor, TEST, "original\nextra\n")
    assert uf(refactor, "scope", CHANGE).returncode == 0


def test_new_test_passes(refactor):
    plan(refactor, file="tests/new.py")
    write(refactor, "tests/new.py", "new\n")
    git(refactor, "add", "tests/new.py")
    assert uf(refactor, "scope", CHANGE).returncode == 0


@pytest.mark.parametrize("source", ["contract", "file"])
def test_conflicting_deltas(refactor, source):
    if source == "contract":
        plan(refactor, scenarios=[{"name": "Allowed file exists", "source": "specs/demo/spec.md"}])
    else:
        write(refactor, f"openspec/changes/{CHANGE}/specs/demo/spec.md", "## REMOVED Requirements\n")
    result = uf(refactor, "lint", CHANGE)
    assert result.returncode == 1 and "B5:" in result.stderr
    plan(refactor, skip_specs=False)
    assert uf(refactor, "lint", CHANGE).returncode == 0
    write(refactor, TEST, "changed\n")
    assert uf(refactor, "scope", CHANGE).returncode == 0


def test_missing_deltas_and_invalid_flag(refactor):
    plan(refactor, skip_specs=False)
    assert "B5:" in uf(refactor, "lint", CHANGE).stderr
    plan(refactor, skip_specs="true")
    assert "skip_specs" in uf(refactor, "contract", "check", CHANGE).stdout


@pytest.mark.parametrize("mode", ["off", "warn"])
def test_nonblocking_modes(refactor, mode):
    write(refactor, ".ultra_flow/config.toml", f'[modules.b5]\nmode = "{mode}"\n')
    write(refactor, TEST, "changed\n")
    assert uf(refactor, "scope", CHANGE).returncode == 0
    report = modules.report_path(refactor / ".ultra_flow", CHANGE)
    if mode == "warn":
        assert json.loads(report.read_text())["reason"] == REASON
    else:
        assert not report.exists()


def test_b5_module(repo):
    module = modules.discover()["b5"]
    assert module.default_mode == next(p.default_mode for p in PRINCIPLES if p.id == "B5")
    assert testing.run(module) == []
    assert uf(repo, "lint", CHANGE).returncode == 0
