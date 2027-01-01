import json
import shutil
import subprocess
import sys

import pytest
from test_plan_exec import FIXTURES

from ultra_flow import approval, state
from ultra_flow.cli import main

FAST = [sys.executable, "-c", "import pathlib, sys; sys.exit('BROKEN' in pathlib.Path('core.py').read_text())"]


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


@pytest.fixture
def repo(tmp_path):
    """plan-diamond as a git repo with the change branch, task 1 branched from it in its own worktree."""
    root = tmp_path / "repo"
    shutil.copytree(FIXTURES / "plan-diamond", root)
    (root / ".ultra_flow/config.toml").write_text(f'[[paths]]\nglob = "**/*.py"\ncheck.fast = {json.dumps(FAST)}\n')
    changes = root / ".ultra_flow/changes/demo"
    h, cfg = approval.approval_hash(root / ".ultra_flow", "demo")
    state.write_json(changes / "approval.json", {**state.read_json(changes / "approval.json"), "hash": h, "config_hash": cfg})
    (root / ".gitignore").write_text(".ultra_flow/runs/\n.ultra_flow/journal*\n")
    git(tmp_path, "init", "-q", "-b", "trunk", str(root))
    git(root, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init", "--allow-empty")
    git(root, "add", "-A")
    git(root, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "change")
    git(root, "branch", "uf/demo/main")
    git(root, "worktree", "add", "-q", "-b", "uf/demo/1", str(tmp_path / "wt1"), "uf/demo/main")
    return root, tmp_path / "wt1"


def commit(tree, name, text="ok\n"):
    (tree / name).write_text(text)
    git(tree, "add", name)
    git(tree, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", name)


def done(root, capsys, task="1", *extra):
    code = main(["-C", str(root), "task-done", "demo", task, *extra])
    out = capsys.readouterr()
    return code, (json.loads(out.out) if out.out else None), out.err


def test_good_task_passes_and_is_recorded(repo, capsys):
    root, wt = repo
    commit(wt, "core.py")
    code, verdict, _ = done(root, capsys)
    assert code == 0 and verdict["ok"], verdict
    assert verdict["files"] == ["core.py"] and len(verdict["commits"]) == 1
    assert verdict["checks"]["tests"][0]["outcome"] == "passed"
    assert json.loads((root / ".ultra_flow/runs/demo/1.json").read_text()) == verdict


def test_empty_commit_range_fails(repo, capsys):
    code, verdict, _ = done(repo[0], capsys)
    assert code == 1 and "no work committed" in " ".join(verdict["problems"])


def test_uncommitted_file_fails(repo, capsys):
    root, wt = repo
    commit(wt, "core.py")
    (wt / "core.py").write_text("more\n")
    code, verdict, _ = done(root, capsys)
    assert code == 1 and any(p.startswith("uncommitted") for p in verdict["problems"])


def test_out_of_files_commit_fails(repo, capsys):
    root, wt = repo
    commit(wt, "core.py")
    commit(wt, "left.py")
    code, verdict, _ = done(root, capsys)
    assert code == 1 and "outside Files of task 1: left.py" in verdict["problems"]


def test_failing_test_fails(repo, capsys):
    root, wt = repo
    commit(wt, "core.py", "BROKEN\n")
    code, verdict, _ = done(root, capsys)
    assert code == 1 and any("check.fast" in p for p in verdict["problems"])


def test_wrong_base_is_rejected_with_the_rebase_command(repo, capsys):
    root, _ = repo
    commit(root, "trunk.txt")  # the default branch moves on; a task branched from it misses nothing of uf/demo/main
    git(root, "branch", "-f", "uf/demo/main", "HEAD")
    code, verdict, _ = done(root, capsys)
    assert code == 1 and "git rebase uf/demo/main uf/demo/1" in verdict["problems"][0]
    assert main(["-C", str(root), "task-start", "demo", "1"]) == 1
    assert "git rebase uf/demo/main uf/demo/1" in capsys.readouterr().err


def test_task_must_start_after_its_depends(repo, capsys):
    root, wt = repo
    commit(wt, "core.py")
    git(root, "worktree", "add", "-q", "-b", "uf/demo/2", str(root.parent / "wt2"), "uf/demo/main")
    assert main(["-C", str(root), "task-start", "demo", "2"]) == 1
    assert "does not start at uf/demo/1" in capsys.readouterr().err
    git(root.parent / "wt2", "merge", "-q", "uf/demo/1")
    assert main(["-C", str(root), "task-start", "demo", "2"]) == 0


def test_verdict_matches_the_schema_shape(repo, capsys):
    root, wt = repo
    commit(wt, "core.py")
    schema = json.loads((FIXTURES.parent.parent.parent / "docs/reference/task-done.schema.json").read_text())
    assert set(done(root, capsys)[1]) == set(schema["required"])
