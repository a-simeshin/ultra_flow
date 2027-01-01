import hashlib
import json
from pathlib import Path

import pytest

from ultra_flow import install, render
from ultra_flow.cli import main


@pytest.mark.parametrize("scope", ["local", "global"])
def test_hermes_install_tree(tmp_path, monkeypatch, scope, capsys):
    home = tmp_path / "profile" if scope == "global" else tmp_path / ".hermes"
    monkeypatch.setenv("HERMES_HOME", str(tmp_path / "profile"))
    args = ["-C", str(tmp_path), "install", "hermes", f"--{scope}"]
    assert main([*args, "--dry-run"]) == 0
    assert not home.exists()
    files = install.plan("hermes", home, False)
    manifest = json.loads(files[install.MANIFEST])
    assert manifest == {name: hashlib.sha256(data).hexdigest() for name, data in files.items() if name != install.MANIFEST}
    assert files["plugins/ultra_flow/core-path"].decode() == str(Path(install.__file__).resolve().parents[1])
    golden = Path(__file__).parent / "golden/hermes.txt"
    expected = {"plugins/ultra_flow/" + name: digest for digest, name in
                (line.split("  ") for line in golden.read_text().splitlines())}
    del manifest["plugins/ultra_flow/core-path"]
    assert manifest == expected
    assert set(capsys.readouterr().out.splitlines()) == {str(home / name) for name in files}
    if scope == "local":
        assert main(args) == 0
        assert {p.relative_to(home).as_posix(): p.read_bytes() for p in home.rglob("*") if p.is_file()} == files
        assert not (tmp_path / "profile").exists()


def test_hermes_rejects_plugin_link(tmp_path):
    home = tmp_path / ".hermes"
    home.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    try:
        (home / "plugins").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks unavailable")
    assert main(["-C", str(tmp_path), "install", "hermes", "--local"]) == 1
    assert not list(outside.iterdir())


def test_preserve_edits(tmp_path):
    args = ["-C", str(tmp_path), "install", "hermes", "--local"]
    assert main(args) == 0
    plugin = tmp_path / ".hermes/plugins/ultra_flow/__init__.py"
    plugin.write_text("custom")
    assert main(args) == 1
    assert plugin.read_text() == "custom"
    assert plugin.with_name("__init__.py.new").read_bytes() == (render.adapters_dir() / "hermes/__init__.py").read_bytes()
    assert main([*args, "--force"]) == 0
    assert plugin.read_bytes() == (render.adapters_dir() / "hermes/__init__.py").read_bytes()
