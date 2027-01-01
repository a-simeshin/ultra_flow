import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "plugins/okf-wiki/tools"
SCRIPT = TOOLS / "split_notes.py"
FIXTURE = ROOT / "tests/fixtures/okf/split"
PAGES = ["fake-clocks", "project-page", "code-sample", "fake-clocks-2", "links-external"]


@pytest.fixture
def base(tmp_path):
    return Path(shutil.copytree(FIXTURE, tmp_path / "wiki"))


def run(base, *args):
    return subprocess.run([sys.executable, SCRIPT, base, *args], check=False, capture_output=True, text=True)


def snapshot(base):
    return {path: path.read_bytes() for path in base.rglob("*") if path.is_file()}


def text_hash(chunks):
    """Independent of the script: heading plus trimmed text, links reduced to their label."""
    joined = "\n\n".join(f"{heading}\n{re.sub(r'\]\([^)]*\)', ']', text).strip()}" for heading, text in chunks)
    return hashlib.sha256(joined.encode()).hexdigest()


def test_five_sections_become_five_pages(base):
    notes = base / "knowledge/demo-notes.md"
    # The fenced "## Not a section" line is not a section heading.
    original = re.split(r"^## (?!Not a section)", notes.read_text(encoding="utf-8"), flags=re.MULTILINE)[1:]
    before = text_hash(chunk.partition("\n")[::2] for chunk in original)

    result = run(base)
    assert result.returncode == 0, result
    assert "knowledge/demo-notes.md: 5 sections" in result.stdout
    assert "problems: 0" in result.stdout.splitlines()

    folder = base / "knowledge/demo"
    assert sorted(path.stem for path in folder.glob("*.md") if path.name != "index.md") == sorted(PAGES)
    chunks = []
    for name in PAGES:
        text = (folder / f"{name}.md").read_text(encoding="utf-8")
        front, body = text.split("---\n")[1:3]
        assert "type: Notes" in front and "tags: [python, testing]" in front
        heading, _, rest = body.partition("\n")
        assert f'title: "{heading[2:]}"' in front
        chunks.append((heading[2:], rest))
    assert text_hash(chunks) == before

    moved = (folder / "project-page.md").read_text(encoding="utf-8")
    assert "[the project](../../projects/demo.md)" in moved and "[tags](../../tags.md#tags)" in moved
    assert "## Not a section" in (folder / "code-sample.md").read_text(encoding="utf-8")
    index = notes.read_text(encoding="utf-8")
    assert "\n## " not in index and "Lessons recorded while working on Demo." in index
    assert "- [Links: external](demo/links-external.md)" in index
    again = run(base)
    assert (again.returncode, again.stdout) == (0, "")


def test_dry_run_writes_nothing(base):
    before = snapshot(base)
    result = run(base, "--dry-run")
    assert result.returncode == 0, result
    assert "knowledge/demo-notes.md: 5 sections" in result.stdout
    assert "  -> knowledge/demo/fake-clocks-2.md" in result.stdout
    assert snapshot(base) == before


def test_lost_text_fails_the_hash_check(base, monkeypatch):
    monkeypatch.syspath_prepend(str(TOOLS))
    import split_notes

    original = split_notes.write

    def lossy(base, migration):
        original(base, migration)
        page = migration[4][1][0]
        page.write_text(page.read_text(encoding="utf-8").replace("See ", ""), encoding="utf-8")

    monkeypatch.setattr(split_notes, "write", lossy)
    monkeypatch.setattr(sys, "argv", ["split_notes.py", str(base)])
    assert split_notes.main() == 1


def test_existing_page_blocks_migration(base):
    (base / "knowledge/demo").mkdir()
    (base / "knowledge/demo/code-sample.md").write_text("---\ntype: Note\n---\n", encoding="utf-8")
    before = snapshot(base)
    result = run(base)
    assert result.returncode == 1
    assert "knowledge/demo/code-sample.md: already exists" in result.stdout
    assert snapshot(base) == before
