import json

import pytest
from test_b1_count import commit, git
from test_gate_b1 import CHANGE, repo, uf  # noqa: F401

from ultra_flow import modules
from ultra_flow.gates import b8
from ultra_flow.modules import testing


@pytest.fixture
def enabled(repo):  # noqa: F811
    (repo / ".ultra_flow/config.toml").write_text('[modules.b8]\nmode = "block"\n')
    (repo / "src/allowed.txt").write_text("changed\n")
    return repo


@pytest.mark.parametrize("comment", ["# TODO fix", "# old_call(x)"])
def test_rejection(enabled, comment):
    (enabled / "example.py").write_text(comment + "\n")
    result = uf(enabled, "scope", CHANGE)
    assert result.returncode == 1 and "ESCALATE: B8 example.py:1" in result.stdout
    assert "B8 example.py:1" in uf(enabled, "lint", CHANGE).stderr


def test_allowed(enabled):
    (enabled / "example.py").write_text(
        '# TODO #42 fix\n# explain why\n# this is fine\n# heading\n# FIXME ABC-123\n'
        '# XXX https://example.org/1\n# HACK http://example.org/2\n'
        'msg = "# TODO fix"\nold_call(x)\n'
    )
    assert uf(enabled, "scope", CHANGE).returncode == 0


def test_multiline_call(enabled):
    (enabled / "example.js").write_text("/* oldCall(\n * x\n * ); */\n")
    assert b8.check(enabled, {}, {})["findings"] == [
        {"path": "example.js", "line": 1, "message": "commented-out code"},
    ]


def test_added_lines_only(enabled):
    path = enabled / "example.js"
    path.write_text("/* FIXME old\n * explanation\n */\n")
    base = commit(enabled)
    path.write_text('/* FIXME old\n * oldCall(x);\n */\nconst msg = "// TODO"; // XXX fix\n')
    git(enabled, "add", "example.js")
    with path.open("a") as stream:
        stream.write("// explain why\n// x = 1\n// broken(;\n// HACK ABC-123\n")
    result = b8.check(enabled, {"base_sha": base}, {})
    assert [(f["line"], f["message"]) for f in result["findings"]] == [
        (2, "commented-out code"), (4, "XXX without an issue link"), (6, "commented-out code"),
    ]


@pytest.mark.parametrize("mode", ["block", "warn", "off"])
def test_b11(enabled, mode):
    (enabled / ".ultra_flow/principles.toml").write_text(f'[principles.B11]\nenabled = true\nmode = "{mode}"\n')
    (enabled / "example.py").write_text("# FIXME fix\n")
    result = uf(enabled, "scope", CHANGE)
    if mode == "off":
        assert result.returncode == 1 and "FIXME without an issue link" in result.stdout
    else:
        assert result.returncode == 0 and "covered by B11" in result.stdout
        assert "FIXME" not in result.stdout
        assert not modules.report_path(enabled / ".ultra_flow", CHANGE).exists()


def test_modes(enabled):
    state = enabled / ".ultra_flow"
    (state / "config.toml").write_text("")
    (enabled / "example.py").write_text("x = 1  # HACK fix\n")
    report = modules.report_path(state, CHANGE)
    assert uf(enabled, "scope", CHANGE).returncode == 0
    assert not report.exists()
    (state / "principles.toml").write_text('[principles.B8]\nenabled = true\nmode = "warn"\n')
    assert uf(enabled, "scope", CHANGE).returncode == 0
    assert json.loads(report.read_text())["module"] == "b8"
    (state / "config.toml").write_text('[modules.b8]\nmode = "off"\n')
    assert uf(enabled, "scope", CHANGE).returncode == 0
    assert len(report.read_text().splitlines()) == 1


def test_b8_module():
    module = modules.discover()["b8"]
    assert module.default_mode == "off"
    assert testing.run(module) == []
