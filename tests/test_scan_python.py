import subprocess
from pathlib import Path

from ultra_flow import scan
from ultra_flow.scan import Finding, code_lines, scan_file
from ultra_flow.scan.diff import added_lines
from ultra_flow.scan.python import comments

FIXTURES = Path(__file__).parent / "fixtures/scan/python"


def fixture(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_strings():
    text = fixture("strings.py")
    assert scan_file("sample.py", text) == []
    assert code_lines("sample.py", text) == set(range(1, 7))


def test_scopes():
    text = fixture("scopes.py")
    assert comments(text) == [
        Finding(1, 0, "docstring", '"""Module\ndocumentation."""'),
        Finding(3, 0, "comment", "# standalone"),
        Finding(5, 4, "docstring", '"Class"'),
        Finding(7, 8, "docstring", '"Method"'),
        Finding(8, 18, "trailing", "# trailing"),
        Finding(11, 4, "docstring", '"Async"'),
        Finding(13, 8, "docstring", '"Nested"'),
        Finding(15, 4, "string_statement", '"""Bare\n    string"""'),
    ]
    assert code_lines("sample.py", text) == {4, 6, 8, 10, 12, 14, 17}


def test_mixed_lines_and_character_columns():
    text = 'def café(): "doc"; return 1  # note\r\n"bare"  # note'
    assert comments(text)[0] == Finding(1, 12, "docstring", '"doc"')
    assert code_lines("sample.py", text) == {1}
    assert code_lines("sample.py", '"doc"; # note') == set()
    assert scan_file("unknown.xyz", text) is None
    assert code_lines("unknown.xyz", "# keep\n \ntext") == {1, 3}


def test_directives():
    text = fixture("directives.txt")
    assert [f.kind for f in comments(text)] == ["directive"] * 10
    assert code_lines("sample.py", text) == {8, 9, 10}
    other = "\n#!late\n# noqaextra\n# type: ignored\n# /// script\n# unclosed"
    assert [f.kind for f in comments(other)] == ["comment"] * 5


def test_headers(tmp_path):
    text = fixture("header.py")
    path = tmp_path / "a.py"
    path.write_text(text)
    (tmp_path / "b.py").write_text("pass")
    assert [f.kind for f in scan_file(path, text)] == ["comment", "comment"]
    (tmp_path / "c.py").write_text(text)
    scan._common_header.cache_clear()
    assert [f.kind for f in scan_file(path, text)] == ["directive", "directive"]
    state = tmp_path / ".ultra_flow"
    state.mkdir()
    (state / "principles.toml").write_text('[b11]\nlicense_header = "# Example terms"')
    assert [f.kind for f in scan_file(path, "# Example terms\n# note")] == ["directive", "comment"]
    assert scan_file(path, "pass\n# Example terms")[0].kind == "comment"


def test_invalid_source():
    for text in ('# safe\n"""unfinished\n# inside', "# safe\nif :"):
        assert comments(text) == [Finding(1, 0, "comment", "# safe")]
        assert 2 in code_lines("sample.py", text)


def test_added_lines(tmp_path):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, text=True).strip()

    git("init")
    git("config", "user.name", "Scanner Test")
    git("config", "user.email", "scanner@example.org")
    old = tmp_path / "old.py"
    old.write_text("a\nb\nc\nd\ne\nf\ng\n")
    git("add", ".")
    git("commit", "-m", "Base")
    base = git("rev-parse", "HEAD")
    new = tmp_path / "new name.py"
    old.rename(new)
    new.write_text("a\nB\nc\nd\nf\ng\nh\ni\n")
    (tmp_path / "data.bin").write_bytes(b"a\0b")
    (tmp_path / "café.py").write_text("++ b/fake\npass\n")
    git("add", ".")
    git("commit", "-m", "Rename and edit")
    new.write_text(new.read_text() + "j\n")
    assert added_lines(tmp_path, base) == {"new name.py": [2, 7, 8], "café.py": [1, 2]}
    assert added_lines(tmp_path, base, None)["new name.py"] == [2, 7, 8, 9]
    assert added_lines(tmp_path, base, paths=["café.py"]) == {"café.py": [1, 2]}
