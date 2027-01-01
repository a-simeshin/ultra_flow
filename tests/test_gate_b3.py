import hashlib
import subprocess
import sys

import pytest

from ultra_flow import project
from ultra_flow.gates import b3

FIXED = "def add(a, b):\n    return a + b\n"
CHECK = [sys.executable, "-B", "-c", "import calc; assert calc.add(2, 2) == 4"]


@pytest.fixture
def proj(tmp_path):
    root = tmp_path / "p"
    (root / ".ultra_flow").mkdir(parents=True)
    (root / "calc.py").write_text("def add(a, b):\n    return a - b\n")
    git = ["git", "-c", "user.name=T", "-c", "user.email=t@e.org"]
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run([*git, "add", "-A"], cwd=root, check=True)
    subprocess.run([*git, "commit", "-qm", "base", "--no-gpg-sign"], cwd=root, check=True)
    (root / "calc.py").write_text(FIXED)
    (root / "helper.py").write_text("X = 1\n")  # new in the task
    return project.Project(root, root / ".ultra_flow")


def contract(check):
    return {"name": "demo", "tasks": [{"id": "1", "title": "fix add", "files": ["calc.py", "helper.py", "tests/test_calc.py"],
                                       "tests": [], "depends": [], "check": check}]}


def hashes(root):
    return {f: hashlib.sha256((root / f).read_bytes()).hexdigest() for f in ("calc.py", "helper.py")}


def test_check_failing_then_passing_is_accepted(proj):
    before = hashes(proj.root)
    assert b3.check(proj, "demo", contract(CHECK), "1", ["calc.py", "helper.py"]) == {"verdict": "pass"}
    assert hashes(proj.root) == before
    assert not (proj.state / b3.RUNS / "1").exists()


def test_check_passing_without_the_change_is_rejected(proj):
    before = hashes(proj.root)
    result = b3.evaluate(proj, "demo", contract([sys.executable, "-c", "pass"]), "1", ["calc.py", "helper.py"])
    assert result["verdict"] == "fail" and "B3: check does not fail without the change" in result["reason"]
    assert hashes(proj.root) == before


def test_missing_check_and_outside_changes_fail(proj):
    assert "has no check command" in b3.check(proj, "demo", contract(None), "1", ["calc.py"])["reason"]
    outside = b3.check(proj, "demo", contract(CHECK), "1", ["calc.py", "README.md"])
    assert outside["verdict"] == "fail" and "README.md" in outside["reason"]
    assert (proj.root / "calc.py").read_text() == FIXED


def test_interrupted_run_is_restored_by_the_next_uf_call(proj, monkeypatch):
    before = hashes(proj.root)

    def crash(*_args, **_kwargs):
        assert "a - b" in (proj.root / "calc.py").read_text() and not (proj.root / "helper.py").exists()
        raise KeyboardInterrupt  # the process dies between revert and restore

    monkeypatch.setattr(b3, "run_project_command", crash)
    monkeypatch.setattr(b3, "restore", lambda *_: None)  # a killed process runs no finally block
    with pytest.raises(KeyboardInterrupt):
        b3.check(proj, "demo", contract(CHECK), "1", ["calc.py", "helper.py"])
    assert "a - b" in (proj.root / "calc.py").read_text()
    monkeypatch.undo()
    r = subprocess.run(["uf", "-C", str(proj.root), "status"], capture_output=True, text=True, check=False)
    assert "B3 restored 2 product files of task 1" in r.stderr
    assert hashes(proj.root) == before
    assert not (proj.state / b3.RUNS).joinpath("1").exists()


def test_restore_mismatch_keeps_the_backup(proj, monkeypatch):
    real = b3.shutil.copyfile
    monkeypatch.setattr(b3.shutil, "copyfile", lambda src, dst: real(src, dst) if "backup" in str(dst) else None)
    with pytest.raises(b3.RestoreError, match="the backup is in"):
        b3.check(proj, "demo", contract(CHECK), "1", ["calc.py", "helper.py"])
    assert (proj.state / b3.RUNS / "1" / "backup" / "calc.py").read_text() == FIXED


def test_dirty_run_is_not_evidence_of_a_failing_test(proj):
    cmd = [sys.executable, "-c", "from pathlib import Path; Path('leak').touch()"]
    result = b3.check(proj, "demo", contract(cmd), "1", ["calc.py", "helper.py"])
    assert result["verdict"] == "fail" and "T10: leak" in result["reason"]
    assert (proj.root / "calc.py").read_text() == FIXED
