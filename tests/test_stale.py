import subprocess

import test_approval
from test_approval import approve, uf

from ultra_flow import approval, state

repo = test_approval.repo


def git(repo, *args):
    return subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@e.org", *args],
                          cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


def commit(repo, *paths):
    git(repo, "branch", "-M", "main")
    for path in paths:
        (repo / path).write_text(f"new content in {path}\n")
    git(repo, "add", *paths)
    git(repo, "commit", "--no-gpg-sign", "-qm", "change files")
    return git(repo, "rev-parse", "HEAD")


def test_planned_file_requires_reapproval(repo):
    approve(repo)
    sha = commit(repo, "a", "other")
    result = uf(repo, "check", "demo", "--base", "main")
    assert result.returncode == 1, result.stdout + result.stderr
    assert "diff --git a/a b/a" in result.stdout and "+new content in a" in result.stdout
    assert "other" not in result.stdout
    assert "Next" in result.stdout and "uf contract demo\n  uf approve --request demo" in result.stdout
    record = approval.read(repo / ".ultra_flow", "demo")
    assert record["status"] == "stale" and record["stale_base"] == sha and record["stale_files"] == ["a"]
    result = uf(repo, "check", "demo")
    assert result.returncode == 1 and "stale" in result.stderr
    approve(repo)
    assert state.read_json(repo / ".ultra_flow/changes/demo/contract.json")["base_sha"] == sha
    assert uf(repo, "check", "demo").returncode == 0
    assert uf(repo, "check", "demo", "--base").returncode == 0


def test_unrelated_file_only_needs_rebase(repo):
    approve(repo)
    commit(repo, "other")
    result = uf(repo, "check", "demo", "--base", "main")
    assert result.returncode == 0 and "rebase onto main is enough" in result.stdout
    assert uf(repo, "check", "demo").returncode == 0


def test_default_base_uses_origin_head(repo):
    git(repo, "update-ref", "refs/remotes/origin/trunk", "HEAD")
    git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
    commit(repo, "a")
    result = uf(repo, "check", "demo", "--base")
    assert result.returncode == 0 and "rebase onto origin/trunk is enough" in result.stdout


def test_default_base_falls_back_to_master(repo):
    git(repo, "branch", "-M", "master")
    result = uf(repo, "check", "demo", "--base")
    assert result.returncode == 0 and "rebase onto master is enough" in result.stdout


def test_no_base(repo):
    path = repo / ".ultra_flow/changes/demo/contract.json"
    contract = state.read_json(path)
    contract.update(source="manual", base_sha=None)
    state.write_json(path, contract)
    result = uf(repo, "check", "demo", "--base")
    assert result.returncode == 1 and "no base to compare" in result.stderr
