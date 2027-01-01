import json
import os
import subprocess

import pytest
from conftest import fake_tool

from ultra_flow import modules, project, tracker

REPO = ["--repo", "team/repo"]
VIEW = ["issue", "view", "17", "--json", "body,comments", *REPO]
URL = "https://github.com/team/repo/issues/17"


@pytest.fixture
def proj(tmp, monkeypatch):
    p = project.find(tmp / "proj")
    subprocess.run(["git", "init", "-q"], cwd=p.root, check=True)
    subprocess.run(["git", "remote", "add", "origin", "git@github.com:team/repo.git"], cwd=p.root, check=True)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp / "xdg"))
    fake_tool(tmp / "bin/gh", """
import json
args = sys.argv[1:]
if "--body-file" in args:  # record the body read from stdin in place of "-"
    args[args.index("--body-file") + 1] = sys.stdin.buffer.read().decode("utf-8")
with open("calls", "a", encoding="utf-8") as log:
    print(json.dumps(args), file=log)
if os.getenv("GH_FAIL"):
    print("access denied", file=sys.stderr)
    sys.exit(1)
if sys.argv[2] == "view":
    print(os.environ["GH_VIEW"])
else:
    print("https://github.com/team/repo/issues/17")
""")
    monkeypatch.setenv("PATH", f"{tmp / 'bin'}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.delenv("GH_FAIL", raising=False)
    monkeypatch.setenv("GH_VIEW", json.dumps({"body": "Plan", "comments": [{"body": "Approved"}]}))
    return p


def calls(p):
    return [json.loads(line) for line in (p.root / "calls").read_text().splitlines()]


def test_issue_operations(proj):
    assert tracker.read(proj, 17) == {
        "body": "Plan", "comments": [{"body": "Approved"}], "contract": "Plan", "blockers": [],
    }
    assert tracker.create(proj, "Fix bug", "The plan") == URL
    tracker.comment(proj, 17, "Ready for review")
    tracker.close(proj, 17)
    assert calls(proj) == [
        VIEW,
        ["issue", "create", "--title", "Fix bug", "--body-file", "The plan", *REPO],
        ["issue", "comment", "17", "--body-file", "Ready for review", *REPO],
        ["issue", "close", "17", *REPO],
    ]


def test_blocking_preserves_body_and_skips_duplicate(proj, monkeypatch):
    tracker.link_blocking(proj, 9, 17)
    body = "Plan\n\nBlocked by #9"
    monkeypatch.setenv("GH_VIEW", json.dumps({"body": body, "comments": []}))
    tracker.link_blocking(proj, 9, 17)
    assert calls(proj) == [VIEW, ["issue", "edit", "17", "--body-file", body, *REPO], VIEW]


def test_status_replaces_only_status_labels(proj, monkeypatch):
    monkeypatch.setenv("GH_VIEW", json.dumps({"labels": [{"name": "bug"}, {"name": "status:todo"}]}))
    tracker.set_status(proj, 17, "doing")
    assert calls(proj) == [
        ["issue", "view", "17", "--json", "labels", *REPO],
        ["issue", "edit", "17", "--add-label", "status:doing", "--remove-label", "status:todo", *REPO],
    ]


@pytest.mark.parametrize("mode", ["warn", "block"])
def test_failed_read_reports_once_without_editing(proj, monkeypatch, mode):
    (proj.state / "config.toml").write_text(f'[modules.tracker]\nmode = "{mode}"\n')
    monkeypatch.setenv("GH_FAIL", "1")
    assert tracker.link_blocking(proj, 9, 17) is None
    assert calls(proj) == [VIEW]
    assert json.loads(modules.report_path(proj.state, "project").read_text()) == {
        "module": "tracker", "failed_open": "link_blocking: access denied",
    }


def test_invalid_response_cannot_overwrite_body(proj, monkeypatch):
    monkeypatch.setenv("GH_VIEW", "{}")
    assert tracker.link_blocking(proj, 9, 17) is None
    assert calls(proj) == [VIEW]
    assert "failed_open" in modules.report_path(proj.state, "project").read_text()


def test_off_skips_gh(proj):
    (proj.state / "config.toml").write_text('[modules.tracker]\nmode = "off"\n')
    assert tracker.close(proj, 17) is None
    assert not (proj.root / "calls").exists()


def test_configured_forge_takes_precedence(proj):
    (proj.state / "config.toml").write_text('[forge]\nkind = "gitlab"\n')
    assert tracker.close(proj, 17) is None
    assert not (proj.root / "calls").exists()
    assert "gitlab" in modules.report_path(proj.state, "project").read_text()
