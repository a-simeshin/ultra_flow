from pathlib import Path

import pytest
import test_lint
from test_context import query, write
from test_lint import CHANGE, uf

repo = test_lint.repo


def test_project_overrides_class_recommendations(repo, monkeypatch, capsys):
    monkeypatch.chdir(repo)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(repo / "config"))
    page, = query(capsys, "--tags", "classes")["items"]
    assert (page["source"], page["topic"], Path(page["path"]).name) == ("bundle", "classes", "classes.md")
    write(repo / ".ultra_flow/knowledge", "team.md", "tags: [classes]\ntopic: classes", "Team rules.")
    page, = query(capsys, "--tags", "classes")["items"]
    assert (page["source"], page["body"]) == ("project", "Team rules.\n")
    split, = query(capsys, "--tags", "decomposition")["items"]
    assert (split["source"], split["topic"]) == ("bundle", "decomposition")


@pytest.mark.parametrize("citation", ["", ", see ", ", see team.md"])
def test_class_citation(repo, citation):
    (repo / CHANGE / "proposal.md").write_text(f"## Why\n\nClass: M (public API{citation})\n")
    result = uf(repo, "lint", "demo")
    if citation.endswith("team.md"):
        assert result.returncode == 0, result.stderr
    else:
        assert result.returncode == 1
        assert "page reference" in result.stderr
