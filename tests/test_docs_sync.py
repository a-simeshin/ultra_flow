import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dev"))
import docs_sync


def commit(root, when, *paths):
    for path in paths:
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(f"{path} {when}\n")
    env = {"GIT_AUTHOR_DATE": f"{when} +0000", "GIT_COMMITTER_DATE": f"{when} +0000"}
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", when],
        cwd=root,
        check=True,
        env={**os.environ, **env},
    )


def test_warns_on_stale_and_missing_twins(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    commit(tmp_path, "2026-01-01T00:00:00", "docs/en/index.md", "docs/ru/index.md", "docs/zh/index.md", "docs/en/a.md", "docs/ru/a.md")
    commit(tmp_path, "2026-01-02T00:00:00", "docs/en/index.md")
    warnings = docs_sync.stale(tmp_path)
    assert warnings == [
        "::warning file=docs/zh/a.md::missing translation of docs/en/a.md",
        "::warning file=docs/ru/index.md::docs/en/index.md changed after its ru translation",
        "::warning file=docs/zh/index.md::docs/en/index.md changed after its zh translation",
    ]


def test_silent_when_translations_are_current(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    commit(tmp_path, "2026-01-01T00:00:00", "docs/en/index.md")
    commit(tmp_path, "2026-01-02T00:00:00", "docs/ru/index.md", "docs/zh/index.md")
    assert docs_sync.stale(tmp_path) == []


def test_generated_reference_needs_no_translations(tmp_path):
    page = tmp_path / "docs/en/reference/cli.md"
    page.parent.mkdir(parents=True)
    page.write_text("# Command line")
    assert docs_sync.stale(tmp_path) == []
