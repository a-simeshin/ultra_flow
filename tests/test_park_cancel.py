import json
import re
import subprocess
from pathlib import Path

import pytest
from test_gates import write
from test_hook import approve, reason

from ultra_flow import journal, lifecycle, project

SRC = Path(__file__).resolve().parent.parent / "src"
FORBIDDEN = re.compile(r"reset --hard|branch -D|checkout \.|restore \.|git clean")
NAME = "demo-k3f9"


def git(root, *args):
    return subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@e.org", "-c", "commit.gpgsign=false", *args],
                          cwd=root, capture_output=True, text=True, check=True).stdout


@pytest.fixture
def repo(tmp, monkeypatch):
    """The minimal project as a real git repo; every git call uf makes is checked against the forbidden list."""
    root = tmp / "proj"
    git(root, "init", "-q", "-b", "main")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "init")
    real = subprocess.run

    def guarded(argv, *a, **kw):
        assert not FORBIDDEN.search(" ".join(argv)), f"uf ran a forbidden git command: {argv}"
        return real(argv, *a, **kw)

    monkeypatch.setattr(lifecycle.subprocess, "run", guarded)
    return root


def refs(root):
    return git(root, "for-each-ref", "--format=%(refname:short)", "refs/heads/uf/").split()


def worktree(root, branch, dirty=False):
    path = root / ".ultra_flow/worktrees" / branch.replace("/", "-")
    git(root, "worktree", "add", "-q", "-b", branch, str(path))
    if dirty:
        (path / "wip.txt").write_text("unsaved\n")
    return path


def test_park_frees_a_clean_worktree_and_keeps_a_dirty_one(repo):
    clean, dirty = worktree(repo, f"uf/{NAME}/1"), worktree(repo, f"uf/{NAME}/2", dirty=True)
    lines = lifecycle.park(project.find(repo), NAME)
    assert not clean.exists() and dirty.exists()
    assert any("uncommitted" in line and dirty.name in line for line in lines)
    assert refs(repo) == [f"uf/{NAME}/1", f"uf/{NAME}/2"], "park keeps branches"
    assert journal.status(repo / ".ultra_flow", NAME)["state"] == "parked"


def test_resume_returns_to_the_state_before_park_and_names_the_branch(repo):
    worktree(repo, f"uf/{NAME}/main")
    p = project.find(repo)
    journal.append(p.state, NAME, "approved")
    lifecycle.park(p, NAME)
    assert lifecycle.resume(p, NAME) == [f"resumed {NAME} on branch uf/{NAME}/main: approved"]


def test_cancel_archives_and_deletes_only_merged_branches(repo):
    git(repo, "branch", f"uf/{NAME}/main")  # merged: points at main
    path = worktree(repo, f"uf/{NAME}/1")
    (path / "work.txt").write_text("done\n")
    git(path, "add", "work.txt")
    git(path, "commit", "-qm", "unmerged work")
    git(repo, "worktree", "remove", str(path))
    lines = lifecycle.cancel(project.find(repo), NAME, "no longer needed")
    archived = repo / ".ultra_flow/changes/archive" / NAME
    assert (archived / "contract.json").is_file() and not (repo / ".ultra_flow/changes" / NAME).exists()
    assert json.loads((archived / "journal.jsonl").read_text().splitlines()[-1])["reason"] == "no longer needed"
    assert git(repo, "status", "--porcelain", "--", ".ultra_flow").count("R ") == 1, "a tracked change moves with git mv"
    assert refs(repo) == [f"uf/{NAME}/1"]
    assert f"deleted merged branch uf/{NAME}/main" in lines
    assert f"kept unmerged branch uf/{NAME}/1; to delete it run: git branch --delete --force uf/{NAME}/1" in lines


def test_writes_inside_files_of_a_parked_change_are_denied(tmp):
    approve(tmp)
    assert write(tmp, "src/allowed.txt") is None
    journal.append(tmp / "proj/.ultra_flow", NAME, "parked")
    assert "no approved change" in reason(write(tmp, "src/allowed.txt"))
    journal.append(tmp / "proj/.ultra_flow", NAME, "resumed")
    assert write(tmp, "src/allowed.txt") is None


def test_uf_source_has_no_destructive_git_command():
    hits = [f"{f}:{n}" for f in SRC.rglob("*.py") for n, line in enumerate(f.read_text().splitlines(), 1) if FORBIDDEN.search(line)]
    assert hits == []
