import json
import os
import shutil
from pathlib import Path

import pytest
from conftest import fake_tool

from ultra_flow import commands, forge, project, tracker

FIXTURES = Path(__file__).parent / "fixtures/tracker"


@pytest.fixture
def root(tmp, monkeypatch):
    for key in ("HOME", "USERPROFILE", "XDG_CONFIG_HOME"):
        monkeypatch.setenv(key, str(tmp / "home"))
    monkeypatch.setenv("PATH", f"{tmp / 'bin'}{os.pathsep}{os.environ['PATH']}")
    fake_tool(tmp / "bin/git", """
assert sys.argv[1:] == ["remote", "-v"]
assert os.path.isfile("here")
print(os.environ["REMOTES"])
""")
    (tmp / "here").touch()
    return tmp


@pytest.mark.parametrize(("remotes", "expected"), [
    ("origin\tgit@github.com:team/repo.git (fetch)", "github"),
    ("upstream https://gitlab.example.org/team/repo.git (fetch)", "gitlab"),
    ("fork https://github.com/x/y (fetch)\norigin ssh://git@gitlab.com/x/y (fetch)", "gitlab"),
    ("origin https://example.org/github.com/gitlab.git (fetch)", "unknown"),
    ("", "unknown"),
])
def test_detect_before_setup(root, monkeypatch, capsys, remotes, expected):
    monkeypatch.setenv("REMOTES", remotes)
    assert commands.main(["tracker", "detect", "-C", str(root)]) == 0
    assert capsys.readouterr().out == expected + "\n"


def test_pocock_tracker_overrides_remote(root, monkeypatch, capsys):
    monkeypatch.setenv("REMOTES", "origin git@github.com:team/repo.git (fetch)")
    agents = root / "docs/agents"
    agents.mkdir(parents=True)
    guide = agents / "issue-tracker.md"
    shutil.copy(FIXTURES / guide.name, guide)
    assert commands.main(["-C", str(root), "tracker", "detect"]) == 0
    assert capsys.readouterr().out == "local\n"
    assert guide.read_bytes() == (FIXTURES / guide.name).read_bytes()


def test_read_pocock_issue(root, monkeypatch):
    p = project.find(root / "proj")
    agents = p.root / "docs/agents"
    agents.mkdir(parents=True)
    shutil.copy(FIXTURES / "triage-labels.md", agents)
    shutil.copy(FIXTURES / "issue.json", p.root)
    monkeypatch.setattr(forge, "_git", lambda *_: "git@github.com:team/repo.git")
    fake_tool(root / "bin/gh", """
assert sys.argv[1:] == ["issue", "view", "17", "--json", "body,comments,labels", "--repo", "team/repo"]
print(open("issue.json", encoding="utf-8").read())
""")
    result = tracker.read(p, 17)
    assert result["contract"] == "Preserve the input order.\n\n## Acceptance criteria\n\nKeep duplicates."
    assert result["body"] == json.loads((FIXTURES / "issue.json").read_text())["body"]
    assert result["blockers"] == [12, 8, 31]
    assert result["triage_roles"] == ["ready-for-agent"]
