import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from ultra_flow import state
from ultra_flow.contract.openspec import plan_hash

FIXTURES = Path(__file__).parent / "fixtures/openspec"
CHANGE = Path("openspec/changes/demo")
CONTRACT = Path(".ultra_flow/changes/demo/contract.json")
UF = shutil.which("uf")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
         "commit", "-qm", "Initial", "--allow-empty", "--no-gpg-sign"],
        cwd=tmp_path, check=True,
    )
    (tmp_path / ".ultra_flow").mkdir()
    shutil.copytree(FIXTURES / "valid", tmp_path / CHANGE)
    (tmp_path / CHANGE / ".openspec.yaml").write_text("schema: spec-driven\n")
    binary = tmp_path / "bin/openspec"
    binary.parent.mkdir()
    binary.write_text('#!/bin/sh\n[ "$*" = "validate demo --strict --no-interactive" ] && [ -d openspec/changes/demo ]\n')
    binary.chmod(0o755)
    monkeypatch.setenv("PATH", str(binary.parent) + os.pathsep + os.environ["PATH"])
    return tmp_path


def convert(repo):
    return subprocess.run([UF, "-C", str(repo), "contract", "demo"], capture_output=True, text=True, check=False)


def tree(root):
    return {p.relative_to(root): p.read_bytes() if p.is_file() else None for p in root.rglob("*")}


def test_golden_contract_and_unchanged_tree(repo):
    before = tree(repo / "openspec")
    result = convert(repo)
    assert result.returncode == 0, result.stderr
    assert tree(repo / "openspec") == before
    expected = json.loads((FIXTURES / "contract.json").read_text())
    expected["base_sha"] = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    assert state.read_json(repo / CONTRACT) == expected


def test_plan_hash(repo):
    change = repo / CHANGE
    original = plan_hash(change)
    assert plan_hash(FIXTURES / "ticked") == original
    tasks = change / "tasks.md"
    tasks.write_bytes(tasks.read_bytes().replace(b"[ ]", b"[X]").replace(b"\n", b"\r\n"))
    assert plan_hash(change) == original
    for path in (tasks, change / "proposal.md", change / "specs/export/spec.md"):
        data = path.read_bytes()
        path.write_bytes(data + b"!")
        assert plan_hash(change) != original
        path.write_bytes(data)


def test_failed_validation_writes_nothing(repo):
    (repo / "bin/openspec").write_text("#!/bin/sh\necho invalid >&2\nexit 1\n")
    before = tree(repo)
    result = convert(repo)
    assert result.returncode == 1 and "invalid" in result.stderr
    assert tree(repo) == before


def test_missing_cli(repo, monkeypatch):
    monkeypatch.setenv("PATH", str(repo / ".ultra_flow"))
    result = convert(repo)
    assert result.returncode == 1 and "npm i -g @fission-ai/openspec" in result.stderr
    assert not (repo / CONTRACT).exists()


def test_missing_files_is_left_for_lint(repo):
    shutil.copyfile(FIXTURES / "without-files/tasks.md", repo / CHANGE / "tasks.md")
    assert convert(repo).returncode == 0
    assert state.read_json(repo / CONTRACT)["tasks"][0]["files"] == []


def test_unknown_dependency_preserves_contract(repo):
    assert convert(repo).returncode == 0
    previous = (repo / CONTRACT).read_bytes()
    tasks = repo / CHANGE / "tasks.md"
    tasks.write_text(tasks.read_text().replace("Depends: `1.1`", "Depends: 1.1, 9"))
    result = convert(repo)
    assert result.returncode == 1 and "unknown task '9'" in result.stderr
    assert (repo / CONTRACT).read_bytes() == previous
