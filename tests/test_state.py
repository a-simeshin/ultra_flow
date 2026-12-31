import json

import pytest

from ultra_flow import state


def test_interrupted_write_leaves_the_old_file(tmp_path, monkeypatch):
    path = tmp_path / "approval.json"
    state.write_json(path, {"schema_version": 1, "hash": "old"})

    def boom(*_):
        raise OSError("disk full")

    monkeypatch.setattr(state.os, "replace", boom)
    with pytest.raises(OSError):
        state.write_json(path, {"schema_version": 1, "hash": "new"})
    assert json.loads(path.read_text())["hash"] == "old"
    assert [p.name for p in tmp_path.iterdir()] == ["approval.json"], "the temp file is cleaned up"


def test_written_files_are_lf_utf8(tmp_path):
    path = tmp_path / "c.json"
    state.write_json(path, {"schema_version": 1, "title": "Привет"})
    raw = path.read_bytes()
    assert b"\r\n" not in raw and "Привет".encode() in raw


def test_crlf_and_lf_hash_the_same(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    (tmp_path / "a/plan.md").write_bytes(b"line one\r\nline two\r\n")
    (tmp_path / "b/plan.md").write_bytes(b"line one\nline two\n")
    assert state.content_hash([tmp_path / "a/plan.md"]) == state.content_hash([tmp_path / "b/plan.md"])


@pytest.mark.parametrize(("version", "ok"), [(1, True), (0, True), (2, False), (None, False), ("1", False)])
def test_read_accepts_current_and_previous_schema(tmp_path, version, ok):
    path = tmp_path / "s.json"
    path.write_text(json.dumps({"schema_version": version}))
    if ok:
        assert state.read_json(path)["schema_version"] == version
    else:
        with pytest.raises(state.StateError, match="schema_version"):
            state.read_json(path)
