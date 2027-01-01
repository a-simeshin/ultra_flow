import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from ultra_flow import config

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "plugins/okf-wiki/tools/okf_reindex.py"
FIXTURES = ROOT / "tests/fixtures/okf"


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root, text=True).strip()


@pytest.fixture
def base(tmp_path):
    root = tmp_path / "wiki"
    (root / "notes").mkdir(parents=True)
    (root / "tags.md").write_text(
        "---\ntype: Dictionary\naliases:\n  tests: testing\n---\n"
        "# Tags\n- python: Language\n- testing: Test strategy\n", encoding="utf-8"
    )
    shutil.copyfile(FIXTURES / "valid.md", root / "notes/clock.md")
    return root


def repository(base):
    remote = base.parent / "remote.git"
    git(base, "init", "-b", "main")
    git(base, "config", "user.name", "OKF Test")
    git(base, "config", "user.email", "test@example.org")
    git(base, "init", "--bare", "-b", "main", str(remote))
    git(base, "remote", "add", "origin", str(remote))
    return remote


def run(*args, problems=0, code=0):
    result = subprocess.run([sys.executable, SCRIPT, *args], check=False, capture_output=True, text=True)
    assert result.returncode == code, result
    assert f"problems: {problems}" in result.stdout.splitlines()
    return result.stdout


def test_unknown_tag_blocks_commit(base):
    remote = repository(base)
    (base / "extra.md").write_text("---\ntype: Note\ntags: [testing, typo]\n---\n", encoding="utf-8")
    for args in [("--no-push",), ()]:
        output = run(base, *args, problems=1, code=1)
        assert "extra.md: unknown tag typo" in output
        assert git(base, "rev-list", "--all") == git(remote, "rev-list", "--all") == ""


def test_clean_base_and_links(base):
    repository(base)
    note = base / "notes/other note.md"
    note.write_text(
        "---\ntype: Guide\ntitle: Clock guide\ntags:\n  - testing\n---\n"
        "[clock](/notes/./clock#example) [index](./index.md) [web](https://example.org)\n"
        "`[example](missing.md)`\n", encoding="utf-8"
    )
    run(base, "--no-push")
    assert git(base, "rev-list", "--all") == ""
    index = base / "notes/index.md"
    content = index.read_text(encoding="utf-8")
    assert "[Testing timeouts](clock.md): Reference" in content
    assert "[Clock guide](other%20note.md): Guide" in content
    assert "[clock](clock.md#example) [index](index.md) [web](https://example.org)" in note.read_text(encoding="utf-8")
    note.unlink()
    run(base, "--no-push")
    assert "Clock guide" not in index.read_text(encoding="utf-8")


def test_report_all_problems(base):
    shutil.copyfile(FIXTURES / "invalid.md", base / "invalid.md")
    (base / "bad.md").write_text(
        "---\ntype: Note\ntags:\n  - tests\n  - bogus\n  - wrong\n---\n[missing](gone.md)\n", encoding="utf-8"
    )
    output = run(base, problems=5, code=1)
    for problem in ("invalid.md: missing type", "alias tests", "unknown tag bogus", "unknown tag wrong", "broken link gone.md"):
        assert problem in output


def test_config(base, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(base.parent))
    config.user_file().parent.mkdir()
    config.user_file().write_text(f"okf_path = {json.dumps(str(base))}\n", encoding="utf-8")
    assert config.load(None)["okf_path"] == (str(base), "user")
    run("--no-push")
    assert (base / "notes/index.md").is_file()


def test_publish_and_retry(base):
    remote = repository(base)
    git(base, "remote", "set-url", "origin", str(base.parent / "missing.git"))
    run(base, code=2)
    commit = git(base, "rev-parse", "HEAD")
    assert not git(base, "status", "--porcelain")
    git(base, "remote", "set-url", "origin", str(remote))
    run(base)
    assert git(remote, "rev-parse", "HEAD") == commit
    assert "Testing timeouts" in git(remote, "show", "HEAD:notes/index.md")
