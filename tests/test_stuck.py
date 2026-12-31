import json

import test_status
from test_park_cancel import git
from test_status import uf

from ultra_flow.hooks.event import Event
from ultra_flow.hooks.gates import bootstrap

repo = test_status.repo


def fail_three_times(repo):
    uf(repo, "contract", "demo")
    for _ in range(3):
        uf(repo, "task", "demo", "1", "start")
        uf(repo, "task", "demo", "1", "fail")


def test_stuck_options(repo):
    assert uf(repo, "config", "get", "stuck.max_failures").strip() == "3\tdefault"
    fail_three_times(repo)
    assert json.loads(uf(repo, "status", "--json"))[0]["stuck"] is True
    assert "stuck" in uf(repo, "status")
    block = uf(repo, "next")
    assert "uf park demo" in block and "uf approve --request demo" in block
    assert "split the task" in block.lower()
    uf(repo, "task", "demo", "2", "fail")
    assert json.loads(uf(repo, "status", "--json"))[0]["stuck"] is False


def test_configured_limit(repo):
    (repo / ".ultra_flow/config.toml").write_text("stuck.max_failures = 5\n")
    fail_three_times(repo)
    assert json.loads(uf(repo, "status", "--json"))[0]["stuck"] is False


def test_resume_preserves_edits(repo):
    for name in "abc":
        (repo / name).write_text("old\n")
    git(repo, "add", "a", "b", "c")
    git(repo, "commit", "-qm", "base")
    uf(repo, "contract", "demo")
    uf(repo, "task", "demo", "1", "fail")
    for name in "abc":
        (repo / name).write_text("new\n")
    git(repo, "add", "b")
    before = git(repo, "status", "--porcelain")
    block = uf(repo, "next")
    assert "building" in block and "task 1 of 2" in block and "last result: fail" in block
    assert "uf task demo 1 start" in block
    assert git(repo, "diff", "--stat", "HEAD", "--", "a", "b").strip() in block
    assert "git restore --source=HEAD --staged --worktree -- a b`" in block
    assert " c |" not in block
    event = Event("session_start", "claude-code", cwd=str(repo), session_id="s-stuck", source="compact")
    assert block.strip() in bootstrap(event).context
    assert git(repo, "status", "--porcelain") == before
