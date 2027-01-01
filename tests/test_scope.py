import json
import subprocess

import pytest
from test_hook import approve, event, run

from ultra_flow import journal

STATE = "proj/.ultra_flow"


@pytest.fixture
def repo(tmp):
    proj = tmp / "proj"
    subprocess.run(["git", "init", "-q"], cwd=proj, check=True)
    subprocess.run(["git", "add", "-A"], cwd=proj, check=True)
    subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@e.org", "commit", "-qm", "fixture", "--no-gpg-sign"], cwd=proj, check=True)
    approve(tmp)
    return tmp


def scope(repo, *args):
    return subprocess.run(["uf", "-C", str(repo / "proj"), "scope", "demo-k3f9", *args], capture_output=True, text=True, check=False)


def test_empty_diff_means_the_builder_produced_nothing(repo):
    r = scope(repo)
    assert r.returncode == 1 and "the builder produced nothing" in r.stdout and "ESCALATE" in r.stdout


def test_three_files_outside_files_escalate(repo):
    for name in ("allowed", "x1", "x2", "x3"):
        (repo / f"proj/src/{name}.txt").write_text("x\n")
    r = scope(repo, "1")
    assert r.returncode == 1 and "ESCALATE: 3 files outside Files" in r.stdout
    last = journal.read(repo / STATE, "demo-k3f9")[-1]
    assert last["event"] == "scope" and last["ok"] is False and last["task"] == "1"


def test_clean_task(repo):
    # B3 (core, block) needs a check that fails without the task's product file.
    with (repo / STATE / "config.toml").open("a") as f:
        f.write("""
[[paths]]
glob = "src/*"
profile = "software"
check.fast = ["python", "-c", "import os, sys; sys.exit(not os.path.exists('src/allowed.txt'))"]
""")
    (repo / "proj/src/allowed.txt").write_text("hello\n")
    r = scope(repo, "1")
    assert r.returncode == 0 and "escalate: no" in r.stdout and r.stdout.rstrip().splitlines()[-2].startswith("working in")


def test_unchanged_task_files_escalate(repo):
    (repo / "proj/README.md").write_text("edited\n")
    assert "task 1 left 1 of its files unchanged" in scope(repo, "1").stdout


@pytest.mark.parametrize(("runtime", "name"), [("claude-code", "claude-code-S6-PostToolUse-Agent.json"), ("gigacode", "gigacode-S6-PostToolUse-agent.json")])
def test_subagent_return_reports_the_artifact_as_context(repo, runtime, name):
    (repo / "proj/src/allowed.txt").write_text("hello\n")
    out = run(runtime, "PostToolUse", event(name, repo))
    assert "changed src/allowed.txt" in out["hookSpecificOutput"]["additionalContext"], "the artifact module must report"


def _background_claude(repo):
    e = event("claude-code-S6-PostToolUse-Agent.json", repo)
    e["tool_input"]["run_in_background"] = True
    return e


@pytest.mark.parametrize(("runtime", "make"), [("claude-code", _background_claude),
                                               ("gigacode", lambda repo: event("gigacode-S6-PostToolUse-background.json", repo))])
def test_background_agent_is_not_checked_yet(repo, runtime, make):
    context = run(runtime, "PostToolUse", make(repo))["hookSpecificOutput"]["additionalContext"]
    assert "nothing is checked yet" in context and "uf scope demo-k3f9" in context


def test_artifact_off_says_nothing(repo):
    (repo / "proj/.ultra_flow/config.toml").write_text('[modules.artifact]\nmode = "off"\n')
    assert run("claude-code", "PostToolUse", event("claude-code-S6-PostToolUse-Agent.json", repo)) is None


def test_no_approved_change_says_nothing(tmp):
    assert run("claude-code", "PostToolUse", event("claude-code-S6-PostToolUse-Agent.json", tmp)) is None


def test_untracked_state_and_plan_files_are_ignored(repo):
    (repo / "proj/openspec/changes/demo-k3f9").mkdir(parents=True)
    (repo / "proj/openspec/changes/demo-k3f9/tasks.md").write_text("- [ ] 1\n")
    (repo / "proj/.ultra_flow/notes.json").write_text(json.dumps({}))
    assert "the builder produced nothing" in scope(repo).stdout


def test_a_nested_worktree_is_not_read_as_a_file(repo):
    # Claude Code Workflow agents with isolation: worktree live under .claude/worktrees/ inside the checkout
    proj = repo / "proj"
    subprocess.run(["git", "worktree", "add", "-q", "--detach", str(proj / ".claude/worktrees/agent-1")], cwd=proj, check=True)
    (repo / "proj/src/allowed.txt").write_text("x\n")
    r = scope(repo)
    assert "Is a directory" not in r.stdout + r.stderr, r.stderr
    assert r.returncode == 0, r.stdout + r.stderr
