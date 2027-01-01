"""Parallel builders share no working tree: uf scope --branch checks each builder's commits and its own worktree."""

import re
import subprocess
from pathlib import Path

import pytest
from test_hook import approve, event, run

ROOT = Path(__file__).resolve().parent.parent
NAME = "demo-k3f9"


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@e.org", *args], cwd=cwd, check=True,
                          capture_output=True, text=True).stdout.strip()


@pytest.fixture
def builders(tmp):
    main = tmp / "proj"
    git(main, "init", "-q")
    git(main, "add", "-A")
    git(main, "commit", "-qm", "fixture", "--no-gpg-sign")
    approve(tmp)
    base = git(main, "rev-parse", "HEAD")
    for name, files in (("a", ["src/allowed.txt"]), ("b", ["src/allowed.txt", "src/evil.txt"])):
        tree = tmp / f"wt-{name}"
        git(main, "worktree", "add", "-q", "-b", f"agent-{name}", str(tree))
        for f in files:
            (tree / f).write_text(f"{name}\n")
        git(tree, "add", "-A")
        git(tree, "commit", "-qm", f"builder {name}", "--no-gpg-sign")
    return main, base


def scope(main, branch, base):
    return subprocess.run(["uf", "-C", str(main), "scope", NAME, "--branch", branch, "--base", base], capture_output=True, text=True, check=False)


def test_an_out_of_files_commit_on_builder_b_fails_b_only(builders):
    main, base = builders
    a, b = scope(main, "agent-a", base), scope(main, "agent-b", base)
    assert "changed src/allowed.txt" in a.stdout and "outside Files" not in a.stdout and "produced nothing" not in a.stdout
    assert "outside Files: src/evil.txt" in b.stdout


def test_uncommitted_work_in_the_builder_worktree_counts(builders, tmp):
    main, base = builders
    (tmp / "wt-a/src/stray.txt").write_text("x\n")
    assert "outside Files: src/stray.txt" in scope(main, "agent-a", base).stdout


def test_a_branch_without_worktree_is_checked_by_its_commits(builders, tmp):
    main, base = builders
    git(main, "worktree", "remove", "--force", str(tmp / "wt-b"))
    r = scope(main, "agent-b", base)
    assert "outside Files: src/evil.txt" in r.stdout and "the branch has no worktree" in r.stdout


def test_a_hook_in_a_linked_worktree_uses_the_main_state(builders, tmp):
    # the worktree carries a committed copy of .ultra_flow/ without the approval; the main checkout's state approves
    assert (tmp / "wt-a/.ultra_flow").is_dir()
    e = event("claude-code-S1-PreToolUse-Write.json", tmp)
    e["tool_input"]["file_path"] = str(tmp / "wt-a/src/allowed.txt")
    e["cwd"] = str(tmp / "wt-a")
    out = run("claude-code", "PreToolUse", e)
    assert (out or {}).get("hookSpecificOutput", {}).get("permissionDecision") != "deny"


def test_uf_builders_never_force_add():
    force = re.compile(r"""add["',\s]+(-f|--force)\b""")
    hits = [f"{p.relative_to(ROOT)}" for tree in ("src", "flow") for p in (ROOT / tree).rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and force.search(p.read_text(encoding="utf-8", errors="replace"))]
    assert hits == []


def test_doctor_reports_the_gsd_branch_guards(tmp):
    from ultra_flow import coexist

    (tmp / "proj/.planning").mkdir()
    rows = {r["id"]: r for r in coexist.rows(tmp / "proj")}
    assert rows["coexist:gsd-core:guards"]["detail"] == "gsd-core guards agent-*, worktree-agent-*"
