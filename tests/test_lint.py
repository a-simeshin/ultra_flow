import os
import shutil
import subprocess
from pathlib import Path

import pytest
from conftest import fake_tool

from ultra_flow import approval, state

FIXTURES = Path(__file__).parent / "fixtures/openspec"
CHANGE = Path("openspec/changes/demo")
STATE = Path(".ultra_flow/changes/demo")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    (tmp_path / ".ultra_flow").mkdir()
    shutil.copytree(FIXTURES / "lint/clean", tmp_path / CHANGE)
    binary = fake_tool(tmp_path / "openspec-cli/openspec", """
if sys.argv[1:] != ["validate", "demo", "--strict", "--no-interactive"]:
    sys.exit(2)
if "SHALL" not in open("openspec/changes/demo/specs/export/spec.md", encoding="utf-8").read():
    print("invalid")
    print("requirement")
    sys.exit(1)""")
    monkeypatch.setenv("PATH", str(binary.parent) + os.pathsep + os.environ["PATH"])
    return tmp_path


def uf(repo, *args):
    return subprocess.run(["uf", "-C", str(repo), *args], capture_output=True, text=True, check=False)


@pytest.mark.parametrize(("fixture", "problem"), [
    ("without-files", "task 1 has no Files"),
    ("lint/without-tests", "task 1 has no Tests"),
    ("lint/untested", 'scenario "Export rows"'),
    ("lint/short", "## Purpose"),
    ("lint/invalid", "openspec validate --strict failed: invalid requirement"),
    ("size/m", "class M: delta.html"),
    ("size/l", "class L: delta.html"),
])
def test_lint_rule(repo, fixture, problem):
    shutil.copytree(FIXTURES / fixture, repo / CHANGE, dirs_exist_ok=True)
    result = uf(repo, "lint", "demo")
    assert result.returncode == 1
    assert problem in result.stderr
    assert len(result.stderr.splitlines()) == 1


def test_lint_all(repo):
    (repo / "openspec/changes/archive").mkdir()
    assert uf(repo, "lint").returncode == 0
    shutil.copytree(FIXTURES / "lint/without-tests", repo / CHANGE, dirs_exist_ok=True)
    assert uf(repo, "lint").stderr == "demo: task 1 has no Tests\n"


def test_existing_capability_and_delta(repo):
    shutil.copytree(FIXTURES / "lint/short", repo / CHANGE, dirs_exist_ok=True)
    shutil.copytree(FIXTURES / "size/l", repo / CHANGE, dirs_exist_ok=True)
    shutil.copytree(repo / CHANGE / "specs", repo / "openspec/specs")
    (repo / CHANGE / "delta.html").touch()
    assert uf(repo, "lint", "demo").returncode == 0


def convert(repo):
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                    "commit", "-qm", "Initial", "--allow-empty", "--no-gpg-sign"], cwd=repo, check=True)
    assert uf(repo, "contract", "demo").returncode == 0


def test_request_refuses_missing_tests(repo):
    shutil.copytree(FIXTURES / "lint/without-tests", repo / CHANGE, dirs_exist_ok=True)
    convert(repo)
    result = uf(repo, "approve", "--request", "demo")
    assert result.returncode == 1
    assert "task 1 has no Tests" in result.stderr
    assert not (repo / STATE / "approval.json").exists()


def test_clean_request(repo):
    convert(repo)
    result = uf(repo, "approve", "--request", "demo")
    assert result.returncode == 0, result.stderr
    pending = state.read_json(repo / STATE / "approval.json")
    assert pending["status"] == "pending"
    assert pending["hash"] == approval.approval_hash(repo / ".ultra_flow", "demo")[0]
    assert f"approve {pending['nonce']}" in result.stdout


def test_stale_contract(repo):
    convert(repo)
    (repo / CHANGE / "proposal.md").write_text("New plan")
    result = uf(repo, "approve", "--request", "demo")
    assert result.returncode == 1 and "uf contract demo" in result.stderr
    assert not (repo / STATE / "approval.json").exists()


def test_manual_contract(repo):
    contract = state.read_json(FIXTURES / "contract.json")
    contract.update(source="manual", plan_hash=None)
    contract["tasks"][0]["tests"] = []
    state.write_json(repo / STATE / "contract.json", contract)
    shutil.rmtree(repo / "openspec")
    assert uf(repo, "size", "demo").stdout == "S: 3 files; modules: .\n"
    result = uf(repo, "lint")
    assert result.returncode == 1
    assert "task 1.1 has no Tests" in result.stderr
    assert 'scenario "Empty input"' in result.stderr


def test_approved_change_is_skipped_only_in_batch(repo):
    convert(repo)
    approval.request(repo / ".ultra_flow", "demo")
    approval.record(repo / ".ultra_flow", "demo", "command", "test")
    shutil.copytree(FIXTURES / "lint/short", repo / CHANGE, dirs_exist_ok=True)
    assert uf(repo, "lint").returncode == 0
    assert uf(repo, "lint", "demo").returncode == 1


MODIFIED = ("## MODIFIED Requirements\n\n### Requirement: {req}\nThe command SHALL write one line per record.\n\n"
            "#### Scenario: Export rows\n- **WHEN** two records are exported\n- **THEN** the output contains two lines\n")


@pytest.mark.parametrize(("other_req", "fails"), [("Export records", True), ("Import records", False)])
def test_two_open_changes_modifying_one_requirement(repo, other_req, fails):
    (repo / "openspec/specs/export").mkdir(parents=True)
    (repo / "openspec/specs/export/spec.md").write_text("# export\n")
    (repo / CHANGE / "specs/export/spec.md").write_text(MODIFIED.format(req="Export records"))
    other = repo / "openspec/changes/other/specs/export"
    other.mkdir(parents=True)
    (other / "spec.md").write_text(MODIFIED.format(req=other_req))
    r = uf(repo, "lint", "demo")
    assert r.returncode == int(fails), r.stderr
    assert ('requirement "Export records" is also MODIFIED by open change other' in r.stderr) == fails
