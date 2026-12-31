import pytest
from test_park_cancel import git

from ultra_flow import approval, journal, state
from ultra_flow.cli import main
from ultra_flow.contract import model


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    for key, value in (("user.name", "T"), ("user.email", "t@e.org"), ("commit.gpgsign", "false")):
        git(tmp_path, "config", key, value)
    (tmp_path / ".ultra_flow/changes/demo").mkdir(parents=True)
    commit(tmp_path, "original")
    return tmp_path


def commit(repo, text):
    (repo / "file.txt").write_text(text + "\n")
    git(repo, "add", "file.txt")
    git(repo, "commit", "-qm", text)
    return git(repo, "rev-parse", "HEAD").strip()


def revert(repo, *args):
    return main(["-C", str(repo), "revert", "demo", *args])


def result(repo):
    [path] = (repo / ".ultra_flow/changes").glob("revert-demo-????/contract.json")
    return f"uf/{path.parent.name}/main", state.read_json(path)


def test_merge(repo, capsys):
    git(repo, "switch", "-c", "uf/demo/main")
    commit(repo, "added")
    git(repo, "switch", "main")
    git(repo, "merge", "--no-ff", "uf/demo/main", "-m", "Merge branch 'uf/demo/main'")
    before = git(repo, "rev-parse", "HEAD").strip()
    assert revert(repo) == 0
    branch, plan = result(repo)
    assert git(repo, "log", "-1", "--format=%s", branch).startswith("Revert ")
    assert git(repo, "show", f"{branch}:file.txt") == "original\n"
    assert git(repo, "branch", "--show-current") == "main\n"
    assert git(repo, "rev-parse", "HEAD").strip() == before
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == f"?? .ultra_flow/changes/{plan['name']}/contract.json\n"
    assert git(repo, "worktree", "list", "--porcelain").count("worktree ") == 1
    assert model.validate(plan) == [] and plan["base_sha"] == before
    assert plan["tasks"][0]["files"] == ["file.txt"]
    assert approval.check(repo / ".ultra_flow", plan["name"])
    output = capsys.readouterr().out
    assert "**Next**" in output and f"uf approve --request {plan['name']}" in output
    assert f"git push -u origin {branch}" in output and f"gh pr create --head {branch}" in output
    assert main(["-C", str(repo), "approve", "--request", plan["name"]]) == 0


def test_missing(repo, capsys):
    assert revert(repo) == 1
    assert "--commits" in capsys.readouterr().err
    assert not list((repo / ".ultra_flow/changes").glob("revert-*"))


def test_explicit_newest_first(repo):
    first, second = commit(repo, "first"), commit(repo, "second")
    git(repo, "switch", "-c", "other")
    commit(repo, "unrelated")
    assert revert(repo, "--commits", f"{first},{second}") == 0
    branch, _ = result(repo)
    assert git(repo, "show", f"{branch}:file.txt") == "original\n"
    assert (repo / "file.txt").read_text() == "unrelated\n"


def test_children_before_parent(repo):
    folder = repo / ".ultra_flow"
    for name, field in (("demo", "merge"), ("archive/a", "sha"), ("b", "merge")):
        journal.append(folder, name, "done", **{field: commit(repo, name)})
    state.write_json(folder / "changes/demo/contract.json", {
        "schema_version": 1, "children": [{"name": "b", "depends": ["a"]}, {"name": "a"}],
    })
    assert revert(repo) == 0
    branch, _ = result(repo)
    assert git(repo, "show", f"{branch}:file.txt") == "original\n"


def test_conflict(repo, capsys):
    sha = commit(repo, "first")
    commit(repo, "conflicting edit")
    assert revert(repo, "--commits", sha) == 1
    branch, plan = result(repo)
    wt = repo / ".ultra_flow/worktrees" / plan["name"]
    assert git(wt, "branch", "--show-current").strip() == branch
    assert git(wt, "diff", "--name-only", "--diff-filter=U") == "file.txt\n"
    assert "file.txt" in capsys.readouterr().out.split("**Next**")[1]


def test_child_cycle_stops_before_creating_a_branch(repo, capsys):
    state.write_json(repo / ".ultra_flow/changes/demo/contract.json", {"schema_version": 1, "children": ["demo"]})
    assert revert(repo) == 1
    assert "cycle" in capsys.readouterr().err
    assert not git(repo, "branch", "--list", "uf/revert-*")
