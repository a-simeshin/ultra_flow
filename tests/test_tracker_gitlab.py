import json
import os
import subprocess

import pytest
from conftest import fake_tool

from ultra_flow import modules, project, tracker

REMOTE = "git@gitlab.example.org:team/sub/repo.git"
REPO = ["--repo", REMOTE]
VIEW = ["issue", "view", "17", "--output", "json", *REPO]
API = "projects/team%2Fsub%2Frepo/issues"
HOST = ["--hostname", "gitlab.example.org"]
URL = "https://gitlab.example.org/team/sub/repo/-/issues/17"


@pytest.fixture
def proj(tmp, monkeypatch):
    p = project.find(tmp / "proj")
    subprocess.run(["git", "init", "-q"], cwd=p.root, check=True)
    subprocess.run(["git", "remote", "add", "origin", REMOTE], cwd=p.root, check=True)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp / "xdg"))
    fake_tool(tmp / "bin/glab", """
import json
args = sys.argv[1:]
if args[1] in ("create", "note"):
    args.append(sys.stdin.buffer.read().decode("utf-8"))
with open("calls", "a", encoding="utf-8") as log:
    print(json.dumps(args), file=log)
if os.getenv("GLAB_FAIL"):
    print("access denied", file=sys.stderr)
    sys.exit(1)
if args[1] == "view":
    print(os.environ["GLAB_VIEW"])
elif args[1].endswith("/notes"):
    print(json.dumps([{"body": "# Agent brief\\nOld"}, {"body": "# Agent brief\\nNew"},
                      {"body": "# Agent brief\\nSystem", "system": True}]))
elif args[0] == "api" and "--paginate" in args:
    print(json.dumps([{"link_type": "is_blocked_by", "iid": 9}, {"link_type": "blocks", "iid": 4},
                      {"link_type": "relates_to", "iid": 1}]))
else:
    print("https://gitlab.example.org/team/sub/repo/-/issues/17")
""")
    monkeypatch.setenv("PATH", f"{tmp / 'bin'}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.delenv("GLAB_FAIL", raising=False)
    monkeypatch.setenv("GLAB_VIEW", json.dumps({"description": "Plan", "labels": ["bug", "status:todo"]}))
    return p


def calls(p):
    return [json.loads(line) for line in (p.root / "calls").read_text().splitlines()]


def test_issue_operations(proj):
    assert tracker.read(proj, 17) == {
        "body": "Plan", "comments": [{"body": "# Agent brief\nOld"}, {"body": "# Agent brief\nNew"}],
        "contract": "New", "blockers": [9],
    }
    assert tracker.create(proj, "Fix bug", "The\nplan") == URL
    tracker.comment(proj, 17, "Ready\nfor review")
    tracker.close(proj, 17)
    assert calls(proj) == [
        VIEW,
        ["api", f"{API}/17/notes", *HOST, "--method", "GET", "--raw-field", "order_by=created_at",
         "--raw-field", "sort=asc", "--paginate"],
        ["api", f"{API}/17/links", *HOST, "--paginate"],
        ["issue", "create", "--title", "Fix bug", "--description-file", "-", "--yes", *REPO, "The\nplan"],
        ["issue", "note", "17", *REPO, "Ready\nfor review"],
        ["issue", "close", "17", *REPO],
    ]


def test_blocking_direction(proj):
    tracker.link_blocking(proj, 9, 17)
    assert calls(proj) == [
        ["api", f"{API}/9/links", *HOST, "--method", "POST", "--raw-field", "target_project_id=team/sub/repo",
         "--field", "target_issue_iid=17", "--raw-field", "link_type=blocks"],
    ]


def test_status_replaces_only_status_labels(proj):
    tracker.set_status(proj, 17, "status:doing")
    assert calls(proj) == [
        VIEW, ["issue", "update", "17", "--label", "status:doing", "--unlabel", "status:todo", *REPO],
    ]


def test_failed_read_reports_once_without_editing(proj, monkeypatch):
    monkeypatch.setenv("GLAB_FAIL", "1")
    assert tracker.set_status(proj, 17, "doing") is None
    assert calls(proj) == [VIEW]
    assert json.loads(modules.report_path(proj.state, "project").read_text()) == {
        "module": "tracker", "failed_open": "set_status: access denied",
    }


def test_off_skips_glab(proj):
    (proj.state / "config.toml").write_text('[modules.tracker]\nmode = "off"\n')
    assert tracker.close(proj, 17) is None
    assert not (proj.root / "calls").exists()
