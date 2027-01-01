from pathlib import Path

import pytest

from ultra_flow import modules, project, tracker


@pytest.fixture
def proj(tmp, monkeypatch):
    p = project.find(tmp / "proj")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp / "xdg"))
    (p.state / "config.toml").write_text('[tracker]\nkind = "local"\n')
    return p


def test_issue_operations(proj):
    path = Path(tracker.create(proj, "Fix bug!", "The plan"))
    assert path == proj.root / ".scratch/issues/01-fix-bug.md"
    assert path.read_text().startswith("---\nstatus: open\nblocked_by: []\n---\n")
    assert tracker.read(proj, 1) == {
        "body": "The plan", "comments": [], "contract": "The plan", "blockers": [], "status": "open",
    }
    tracker.comment(proj, path, "# Agent brief\nDo this\n\n## Acceptance\nWorks")
    tracker.comment(proj, "01", "Ready for review")
    tracker.set_status(proj, 1, "status:doing")
    assert "status: doing" in path.read_text()
    tracker.close(proj, 1)
    result = tracker.read(proj, path)
    assert result["status"] == "closed"
    assert result["contract"] == "Do this\n\n## Acceptance\nWorks"
    assert result["comments"][-1] == {"body": "Ready for review"}
    assert path.read_text().count("## Comments") == 1


def test_blocking_preserves_body_and_skips_duplicate(proj):
    a = tracker.create(proj, "First", "A")
    b = tracker.create(proj, "Second", "B")
    tracker.link_blocking(proj, a, b)
    tracker.link_blocking(proj, 1, 2)
    assert "blocked_by: [1]" in Path(b).read_text()
    assert tracker.read(proj, 2)["blockers"] == [1]
    assert tracker.read(proj, 2)["body"] == "B"


def test_feature_directory_and_pocock_ticket(proj):
    (proj.state / "config.toml").write_text('[tracker.local]\ndir = ".scratch/search/issues"\n')
    directory = proj.root / ".scratch/search/issues"
    directory.mkdir(parents=True)
    path = directory / "07-search.md"
    path.write_text("# Search\n\nStatus: claimed\nBlocked by: 02, 05\n\nPlan\n\n## Comments\nOld note\n")
    assert tracker.read(proj, 7)["blockers"] == [2, 5]
    tracker.set_status(proj, 7, "resolved")
    tracker.link_blocking(proj, 6, 7)
    tracker.comment(proj, 7, "New note")
    assert "Status: resolved\nBlocked by: 02, 05, 06" in path.read_text()
    assert tracker.read(proj, 7)["comments"] == [{"body": "Old note"}, {"body": "New note"}]
    assert Path(tracker.create(proj, "Next", "Plan")) == directory / "08-next.md"


def test_guide_selects_local(proj):
    (proj.state / "config.toml").write_text("")
    guide = proj.root / "docs/agents/issue-tracker.md"
    guide.parent.mkdir(parents=True)
    guide.write_text("# Issue tracker: Local Markdown\n")
    assert tracker.create(proj, "Example", "Plan")


def test_failed_update_preserves_file(proj):
    path = Path(tracker.create(proj, "Example", "Plan"))
    path.write_text("---\nstatus: open\n")
    assert tracker.close(proj, 1) is None
    assert path.read_text() == "---\nstatus: open\n"
    assert "failed_open" in modules.report_path(proj.state, "project").read_text()


def test_off_skips_local(proj):
    (proj.state / "config.toml").write_text('[tracker]\nkind = "local"\n[modules.tracker]\nmode = "off"\n')
    assert tracker.create(proj, "Title", "Plan") is None
    assert not (proj.root / ".scratch").exists()


def test_updates_preserve_markdown_and_unrelated_front_matter(proj):
    path = Path(tracker.create(proj, "Example", "Status: example\n\nBlocked by: 03"))
    path.write_text(path.read_text().replace("status: open", "owner: team\nstatus: open"))
    tracker.comment(proj, 1, "Status: note")
    tracker.set_status(proj, 1, "doing")
    tracker.link_blocking(proj, 5, 1)
    result = tracker.read(proj, 1)
    assert result["body"] == "Status: example\n\nBlocked by: 03"
    assert result["comments"] == [{"body": "Status: note"}]
    assert result["blockers"] == [5]
    assert "owner: team" in path.read_text()


def test_directory_cannot_escape_project(proj):
    (proj.state / "config.toml").write_text('[tracker.local]\ndir = "../outside"\n')
    assert tracker.create(proj, "Example", "Plan") is None
    assert not (proj.root.parent / "outside").exists()
