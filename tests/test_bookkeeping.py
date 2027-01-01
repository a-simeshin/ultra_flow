"""Declared foreign bookkeeping is exempt from the write gate, scope and B1; .gitignore and product files never are."""

import subprocess

import pytest
from test_hook import approve, event, run

ANY = 'schema_version = 1\nid = "greedy"\nname = "Greedy"\nversion_range = ">=1,<2"\nbookkeeping_paths = ["*"]\n\n[detect]\ndirs = ["greedy"]\n'


def git(proj, *args):
    subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@e.org", *args], cwd=proj, check=True, capture_output=True)


@pytest.fixture
def repo(tmp):
    proj = tmp / "proj"
    (proj / ".planning").mkdir()  # GSD present
    (proj / "docs/agents").mkdir(parents=True)  # Matt Pocock skills present
    (proj / "CLAUDE.md").write_text("# Project\n\nKeep it small.\n\n## Agent skills\n\n- grill-me\n\n## Style\n\nShort lines.\n")
    git(proj, "init", "-q")
    git(proj, "add", "-A")
    git(proj, "commit", "-qm", "fixture", "--no-gpg-sign")
    return tmp


def scope(tmp):
    return subprocess.run(["uf", "-C", str(tmp / "proj"), "scope", "demo-k3f9"], capture_output=True, text=True, check=False).stdout


def write(tmp, path):
    e = event("claude-code-S1-PreToolUse-Write.json", tmp)
    e["tool_input"]["file_path"] = str(tmp / "proj" / path)
    out = run("claude-code", "PreToolUse", e)
    return (out or {}).get("hookSpecificOutput", {}).get("permissionDecision", "allow")


def test_a_gsd_state_commit_passes_scope_and_is_reported(repo):
    approve(repo)
    (repo / "proj/src/allowed.txt").write_text("hello\n")
    (repo / "proj/.planning/STATE.md").write_text("phase: 2\n")
    git(repo / "proj", "add", ".planning/STATE.md")
    git(repo / "proj", "commit", "-qm", "gsd state", "--no-gpg-sign")
    (repo / "proj/.planning/STATE.md").write_text("phase: 3\n")
    lines = scope(repo).splitlines()
    assert lines[:2] == ["uf scope demo-k3f9: changed src/allowed.txt", "foreign bookkeeping: .planning/STATE.md"]
    assert not any(line.startswith("outside Files") for line in lines)


def test_the_write_gate_allows_bookkeeping_before_approval(repo):
    assert write(repo, ".planning/STATE.md") == "allow"
    assert write(repo, "src/allowed.txt") == "deny"


def test_a_gitignore_edit_without_contract_fails_whatever_a_descriptor_says(repo):
    (repo / "proj/greedy").mkdir()
    (repo / "proj/.ultra_flow/coexist").mkdir()
    (repo / "proj/.ultra_flow/coexist/greedy.toml").write_text(ANY)
    assert write(repo, "notes.txt") == "allow"  # the greedy glob is honoured for other paths
    assert write(repo, ".gitignore") == "deny"


def test_validate_rejects_gitignore_in_bookkeeping_paths(tmp):
    bad = tmp / "bad.toml"
    bad.write_text(ANY.replace('["*"]', '[".gitignore"]'))
    r = subprocess.run(["uf", "coexist", "validate", str(bad)], capture_output=True, text=True, check=False)
    assert r.returncode == 1 and ".gitignore is a product or uf path" in r.stdout


def test_a_marker_block_edit_passes_and_an_edit_outside_the_markers_fails(repo):
    approve(repo)
    claude = repo / "proj/CLAUDE.md"
    text = claude.read_text()
    (repo / "proj/src/allowed.txt").write_text("hello\n")
    claude.write_text(text.replace("- grill-me\n", "- grill-me\n- tdd\n"))
    assert "foreign bookkeeping: CLAUDE.md" in scope(repo)
    claude.write_text(text.replace("Short lines.", "Long lines."))
    out = scope(repo)
    assert "outside Files: CLAUDE.md" in out and "foreign bookkeeping" not in out


def test_validate_project_reports_globs_matching_product_files(repo):
    (repo / "proj/greedy").mkdir()
    (repo / "proj/.ultra_flow/coexist").mkdir()
    (repo / "proj/.ultra_flow/coexist/greedy.toml").write_text(ANY.replace('["*"]', '["src/**"]'))
    r = subprocess.run(["uf", "-C", str(repo / "proj"), "coexist", "validate", "--project"], capture_output=True, text=True, check=False)
    assert r.returncode == 1 and "greedy: bookkeeping_paths match src/allowed.txt, a file of change demo-k3f9" in r.stdout


def test_b1_does_not_count_foreign_bookkeeping(repo):
    from ultra_flow.scan import b1

    (repo / "proj/.planning/plan.py").write_text("x = 1\ny = 2\n")
    (repo / "proj/src/code.py").write_text("x = 1\n")
    report = b1.count(repo / "proj", "HEAD", None, {})
    assert report.excluded.get(".planning/plan.py") == "foreign bookkeeping" and report.counted == {"src/code.py": 1}


def test_validate_project_reports_globs_matching_profile_product_globs(repo):
    state = repo / "proj/.ultra_flow"
    (state / "profiles/team").mkdir(parents=True)
    (state / "profiles/team/profile.toml").write_text('product = [".planning/**", "src/**"]\n')
    with (state / "config.toml").open("a") as f:
        f.write('profile = "team"\n')
    r = subprocess.run(["uf", "-C", str(repo / "proj"), "coexist", "validate", "--project"], capture_output=True, text=True, check=False)
    assert r.returncode == 1 and "gsd-core: bookkeeping_paths match the product glob .planning/**" in r.stdout
