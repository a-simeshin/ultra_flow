import os
import shutil
import subprocess
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures/openspec"
CHANGE = Path("openspec/changes/demo")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=t@e.org", "commit", "-qm", "init", "--allow-empty", "--no-gpg-sign"],
                   cwd=tmp_path, check=True)
    (tmp_path / ".ultra_flow").mkdir()
    shutil.copytree(FIXTURES / "valid", tmp_path / CHANGE)
    shutil.copytree(FIXTURES / "lint/clean", tmp_path / CHANGE, dirs_exist_ok=True)  # passes uf lint
    binary = tmp_path / "bin/openspec"
    binary.parent.mkdir()
    binary.write_text("#!/bin/sh\nexit 0\n")
    binary.chmod(0o755)
    monkeypatch.setenv("PATH", str(binary.parent) + os.pathsep + os.environ["PATH"])
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    assert uf(tmp_path, "contract", "demo").returncode == 0
    return tmp_path


def uf(repo, *args):
    return subprocess.run(["uf", "-C", str(repo), *args], capture_output=True, text=True, check=False)


def approve(repo):
    r = uf(repo, "approve", "--request", "demo")
    assert r.returncode == 0 and "approve " in r.stdout, r.stderr
    r = uf(repo, "approve", "--record", "demo", "--by", "command", "--message", "/ultra_flow:approve demo")
    assert r.returncode == 0 and "APPROVED demo" in r.stdout, r.stderr


def test_request_record_check_then_edit_voids(repo):
    assert "not approved" in uf(repo, "check", "demo").stderr
    approve(repo)
    assert uf(repo, "check", "demo").returncode == 0
    tasks = repo / CHANGE / "tasks.md"
    tasks.write_text(tasks.read_text() + "\n- [ ] 9. Sneak in another task\n")
    assert uf(repo, "contract", "demo").returncode == 0
    r = uf(repo, "check", "demo")
    assert r.returncode == 1 and "edited after approval" in r.stderr


def test_ticking_a_task_keeps_approval(repo):
    approve(repo)
    tasks = repo / CHANGE / "tasks.md"
    tasks.write_text(tasks.read_text().replace("- [ ]", "- [x]", 1))
    assert uf(repo, "contract", "demo").returncode == 0
    assert uf(repo, "check", "demo").returncode == 0


def test_config_change_voids_approval(repo):
    approve(repo)
    (repo / ".ultra_flow/config.toml").write_text('[modules.scope]\nmode = "warn"\n')
    r = uf(repo, "check", "demo")
    assert r.returncode == 1 and "configuration changed" in r.stderr


def test_user_config_does_not_void_approval(repo):
    approve(repo)
    (repo / "xdg/ultra_flow").mkdir(parents=True)
    (repo / "xdg/ultra_flow/config.toml").write_text('[modules.scope]\nmode = "warn"\n')
    assert uf(repo, "check", "demo").returncode == 0


def test_record_without_request_fails(repo):
    r = uf(repo, "approve", "--record", "demo", "--by", "phrase")
    assert r.returncode == 1 and "no pending approval request" in r.stderr


def test_approval_stays_out_of_openspec(repo):
    approve(repo)
    assert not list((repo / "openspec").rglob("approval*"))
    assert (repo / ".ultra_flow/changes/demo/approval.json").exists()
