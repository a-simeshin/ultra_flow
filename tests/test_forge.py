import json
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from conftest import fake_tool

from ultra_flow import done, forge, journal, project
from ultra_flow.principles import config as principles

CHANGE = "demo-k3f9"
GH = {"success": [{"name": "test", "bucket": "pass", "link": "https://ci/1"}],
      "pending": [{"name": "test", "bucket": "pass", "link": "u"}, {"name": "lint", "bucket": "pending", "link": "u"}],
      "failure": [{"name": "test", "bucket": "fail", "link": "https://ci/2"}]}
GLAB = {"success": {"status": "success", "web_url": "w", "jobs": [{"name": "t", "status": "success"}]},
        "pending": {"status": "running", "web_url": "w", "jobs": [{"name": "t", "status": "running"}]},
        "failure": {"status": "failed", "web_url": "w", "jobs": [{"name": "t", "status": "failed", "web_url": "j"}]}}


@pytest.fixture
def proj(tmp, monkeypatch):
    root = tmp / "proj"
    for args in (["init", "-q"], ["add", "-A"], ["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "f"]):
        subprocess.run(["git", *args], cwd=root, check=True)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp / "xdg"))
    monkeypatch.setattr(done, "POLL", 0)
    return project.find(root)


def tool(tmp, monkeypatch, name, output, code=0):
    fake_tool(tmp / "bin" / name, f"print({json.dumps(json.dumps(output))}); sys.exit({code})")
    monkeypatch.setenv("PATH", f"{tmp / 'bin'}{__import__('os').pathsep}{__import__('os').environ['PATH']}")


def kind(proj, value):
    (proj.state / "config.toml").write_text(f'[forge]\nkind = "{value}"\n')


@pytest.mark.parametrize("state", ["success", "pending", "failure"])
def test_github(tmp, proj, monkeypatch, state):
    tool(tmp, monkeypatch, "gh", GH[state])
    kind(proj, "github")
    assert forge.pr_checks(proj, "main").state == state


def test_github_without_pr_is_none(tmp, proj, monkeypatch):
    fake_tool(tmp / "bin/gh", "sys.exit(1)")
    monkeypatch.setenv("PATH", f"{tmp / 'bin'}{__import__('os').pathsep}{__import__('os').environ['PATH']}")
    kind(proj, "github")
    assert forge.pr_checks(proj, "main").state == "none"


@pytest.mark.parametrize("state", ["success", "pending", "failure"])
def test_gitlab(tmp, proj, monkeypatch, state):
    tool(tmp, monkeypatch, "glab", GLAB[state])
    kind(proj, "gitlab")
    assert forge.pr_checks(proj, "main").state == state


@pytest.mark.parametrize("state, statuses", [("success", ["success"]), ("pending", ["success", "pending"]), ("failure", ["failure"])])
def test_gitea(proj, state, statuses):
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            body = json.dumps({"state": state, "statuses": [{"context": f"c{i}", "status": s, "target_url": "t"} for i, s in enumerate(statuses)]})
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        subprocess.run(["git", "remote", "add", "origin", "git@gitea.example:team/repo.git"], cwd=proj.root, check=True)
        (proj.state / "config.toml").write_text(f'[forge]\nkind = "gitea"\nurl = "http://127.0.0.1:{server.server_port}"\n')
        assert forge.pr_checks(proj, "HEAD").state == state
        assert seen[0].startswith("/api/v1/repos/team/repo/commits/")
    finally:
        server.shutdown()


def test_configured_command(tmp, proj):
    fake_tool(tmp / "bin/ci-state", 'print(\'{"state": "failure", "url": "https://ci/9"}\')')
    (proj.state / "config.toml").write_text(f'[forge]\ncommand = ["{(tmp / "bin/ci-state").as_posix()}"]\n')
    checks = forge.pr_checks(proj, "main")
    assert (checks.state, checks.url) == ("failure", "https://ci/9")


def uf_done(proj, *args):
    return subprocess.run(["uf", "-C", str(proj.root), "done", CHANGE, "--branch", "main", *args], capture_output=True, text=True, check=False)


def test_failing_checks_keep_the_change_open(tmp, proj, monkeypatch):
    tool(tmp, monkeypatch, "gh", GH["failure"])
    kind(proj, "github")
    r = uf_done(proj)
    assert r.returncode == 1 and "test: failure https://ci/2" in r.stdout
    assert journal.status(proj.state, CHANGE)["state"] != "done"


def test_green_checks_mark_done_and_record_the_wait(tmp, proj, monkeypatch):
    tool(tmp, monkeypatch, "gh", GH["success"])
    kind(proj, "github")
    assert uf_done(proj).returncode == 0
    assert journal.status(proj.state, CHANGE)["state"] == "done"
    steps = [json.loads(line) for line in (proj.state / "runs/steps.jsonl").read_text().splitlines()]
    assert steps[-1]["step"] == "ci"


def test_b9_off_marks_done_without_ci(proj):
    principles.write(proj.state, {"schema_version": 1, "principles": {"B9": {"enabled": False, "mode": "off", "selected_by": "t", "selected_at": "t"}}})
    r = uf_done(proj)
    assert r.returncode == 0 and "B9 off" in r.stdout
    assert journal.status(proj.state, CHANGE)["state"] == "done"


def test_no_wait_prints_once(tmp, proj, monkeypatch):
    tool(tmp, monkeypatch, "gh", GH["pending"])
    kind(proj, "github")
    r = uf_done(proj, "--no-wait")
    assert r.returncode == 1 and "CI: pending" in r.stdout and "lint: pending" in r.stdout


def test_timeout_prints_the_next_block(tmp, proj, monkeypatch):
    tool(tmp, monkeypatch, "gh", GH["pending"])
    (proj.state / "config.toml").write_text('[forge]\nkind = "github"\n[b9]\ntimeout = 0\n')
    r = uf_done(proj)
    assert r.returncode == 1 and "did not finish within 0 minutes" in r.stderr


def test_a_detected_push_guard_makes_done_ask_the_human_to_push(tmp, proj, monkeypatch):
    from pathlib import Path

    tool(tmp, monkeypatch, "gh", GH["success"])
    kind(proj, "github")
    assert "yourself" not in uf_done(proj, "--no-wait").stdout
    (proj.state / "coexist").mkdir()
    (proj.state / "coexist/pocock.toml").write_text((Path(__file__).parent / "fixtures/coexist/pocock/pocock.toml").read_text())
    (proj.root / "docs/agents").mkdir(parents=True)
    r = uf_done(proj, "--no-wait")
    assert "Next: push main yourself (git push blocks the agent), then I wait for CI" in r.stdout
