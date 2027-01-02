import shutil

import pytest

from ultra_flow import commands, config, docs, runtimes
from ultra_flow.cli import main


def test_reference_is_complete_and_independent_of_user_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "user_file", lambda: pytest.fail("read user settings"))
    monkeypatch.setenv("COLUMNS", "40")
    out = tmp_path / "reference"
    args = ["docs", "reference", "--out", str(out)]
    assert main(args) == 0
    assert main([*args, "--check"]) == 0
    pages = {p.stem: p.read_text(encoding="utf-8") for p in out.glob("*.md")}
    for name in commands.COMMANDS:
        assert f"## uf {name}\n" in pages["cli"]
    assert "uf docs reference --help" in pages["cli"]
    assert "default_mode" in pages["module"]
    assert "providers.<check>.wrapper" in pages["stack"]
    for key in config.load(None, project_only=True):
        assert f"`{key}`" in pages["config"]
    assert "`network.telemetry` | `false` | user" in pages["config"]
    assert "superpowers" in pages["coexist"]
    for runtime in runtimes.load_all().values():
        assert runtime["tested"] in pages["runtimes"]
    (out / "cli.md").unlink()
    assert main([*args, "--check"]) == 1
    assert not (out / "cli.md").exists()


def test_descriptor_edit_requires_regeneration(tmp_path, monkeypatch, capsys):
    folder = shutil.copytree(runtimes._dir(), tmp_path / "runtimes")
    monkeypatch.setattr(runtimes, "_dir", lambda: folder)
    args = ["-C", str(tmp_path), "docs", "reference"]
    assert main(args) == 0
    page = tmp_path / docs.OUT / "runtimes.md"
    before = page.read_bytes()
    descriptor = folder / "codex.toml"
    original = descriptor.read_text(encoding="utf-8")
    descriptor.write_text(original.replace(runtimes.load("codex")["tested"], "==123.4.5"), encoding="utf-8")
    assert main([*args, "--check"]) == 1
    assert "runtimes.md" in capsys.readouterr().err
    assert page.read_bytes() == before
    assert main(args) == 0
    assert b"==123.4.5" in page.read_bytes()
    assert main([*args, "--check"]) == 0
