"""The visual delta: diagram-design checks visual.html before approval, and the approval hash covers it."""

import json

import pytest
import test_approval
from test_approval import CHANGE, approve, uf

from ultra_flow import visual

repo = test_approval.repo  # the fixture: an OpenSpec change demo with its contract
CHECKERS = ".claude/skills/diagram-design/scripts"


@pytest.fixture(autouse=True)
def no_installed_plugin(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude-config"))  # the developer's own plugin cache stays out


def draw(repo, text="<svg></svg>\n", name="visual.html"):
    (repo / CHANGE / name).write_text(text, encoding="utf-8")
    assert uf(repo, "contract", "demo").returncode == 0  # the plan files changed


def checkers(repo, findings):
    folder = repo / CHECKERS
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "self_check.py").write_text('print("OK")\n')
    body = 'import sys\nprint("label overlaps node")\nsys.exit(1)\n' if findings else 'print("0 finding(s).")\n'
    (folder / "verify_geometry.py").write_text(body)


def approval(repo):
    return json.loads((repo / ".ultra_flow/changes/demo/approval.json").read_text())


def test_editing_visual_html_after_approval_voids_it(repo):
    draw(repo)
    approve(repo)
    assert uf(repo, "check", "demo").returncode == 0
    (repo / CHANGE / "visual.html").write_text("<svg><rect/></svg>\n", encoding="utf-8")
    assert "visual.html changed after approval" in uf(repo, "check", "demo").stderr


def test_line_endings_do_not_move_the_visual_hash(repo):
    draw(repo, "<svg>\n</svg>\n")
    approve(repo)
    (repo / CHANGE / "visual.html").write_bytes(b"<svg>\r\n</svg>\r\n")
    assert uf(repo, "check", "demo").returncode == 0


def test_a_checker_finding_fails_the_request(repo):
    draw(repo)
    checkers(repo, findings=True)
    r = uf(repo, "approve", "--request", "demo")
    assert r.returncode != 0 and "label overlaps node" in r.stderr


def test_zero_findings_pass_and_the_report_says_checked(repo):
    draw(repo)
    checkers(repo, findings=False)
    approve(repo)
    assert approval(repo)["visual"] == "checked (diagram-design)"


def test_without_diagram_design_the_mermaid_fallback_is_unchecked(repo):
    draw(repo, "# Design\n\n```mermaid\nflowchart LR\n  a --> b\n```\n", "design.md")
    approve(repo)
    assert approval(repo)["visual"] == "unchecked (Mermaid fallback in design.md)"


def test_setup_style_is_the_marker_profile_or_default(tmp_path):
    assert visual.style(tmp_path) == "default"
    (tmp_path / ".diagram-design").write_text("profile: acme-brand\n")
    assert visual.style(tmp_path) == "acme-brand"
    (tmp_path / ".diagram-design").write_text("profile: ../../etc/passwd\n")
    assert visual.style(tmp_path) == "default"
