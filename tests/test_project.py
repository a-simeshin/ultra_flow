import subprocess

from ultra_flow import project
from ultra_flow.hooks.event import Event


def uf_repo(path, git=True):
    (path / ".ultra_flow/changes").mkdir(parents=True)
    if git:
        subprocess.run(["git", "init", "-q", str(path)], check=True)
        (path / "README.md").write_text("x\n")
        subprocess.run(["git", "-C", str(path), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(path), "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x"], check=True)
    return path


def write(cwd, target):
    return Event(kind="pre_tool", runtime="claude-code", tool="write", input={"file_path": str(target)}, cwd=str(cwd))


def test_write_resolves_to_the_target_repository_not_the_cwd(tmp_path):
    a, b = uf_repo(tmp_path / "a", git=False), uf_repo(tmp_path / "b", git=False)
    assert project.resolve(write(a, b / "src/x.txt")).root == b.resolve()


def test_shell_resolves_from_cwd(tmp_path):
    a = uf_repo(tmp_path / "a", git=False)
    assert project.resolve(Event(kind="pre_tool", runtime="claude-code", tool="shell", cwd=str(a / "sub"))).root == a.resolve()


def test_worktree_without_state_uses_the_main_checkout(tmp_path):
    main = uf_repo(tmp_path / "main")
    subprocess.run(["git", "-C", str(main), "worktree", "add", "-q", str(tmp_path / "wt")], check=True)
    p = project.resolve(write(tmp_path, tmp_path / "wt/src/x.txt"))
    assert p.root == (tmp_path / "wt").resolve() and p.state == (main / ".ultra_flow").resolve()
    assert p.rel(tmp_path / "wt/src/x.txt") == "src/x.txt"


def test_claude_project_dir_is_ignored(tmp_path, monkeypatch):
    a, b = uf_repo(tmp_path / "a", git=False), uf_repo(tmp_path / "b", git=False)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(a))
    assert project.resolve(write(a, b / "x.txt")).root == b.resolve()


def test_repository_without_uf_inside_a_uf_project_is_not_owned(tmp_path):
    outer = uf_repo(tmp_path / "outer", git=False)
    subprocess.run(["git", "init", "-q", str(outer / "vendor/lib")], check=True)
    assert project.resolve(write(outer, outer / "vendor/lib/x.py")) is None
    assert project.resolve(write(outer, tmp_path / "elsewhere/x.py")) is None


def test_same_path_case_rule(monkeypatch):
    monkeypatch.setattr(project.sys, "platform", "darwin")
    assert project.same_path("src/A.txt", "src/a.txt")
    monkeypatch.setattr(project.sys, "platform", "linux")
    assert not project.same_path("src/A.txt", "src/a.txt")
