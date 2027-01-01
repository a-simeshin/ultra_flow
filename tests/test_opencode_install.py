import hashlib
import json
from pathlib import Path

import pytest

from ultra_flow import commands, install


@pytest.mark.parametrize("local", [True, False])
def test_opencode_install_tree(tmp_path, monkeypatch, local):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    root = tmp_path / (".opencode" if local else "xdg/opencode")
    args = ["-C", str(tmp_path), "install", "opencode"]
    if local:
        args.append("--local")
    assert commands.main([*args, "--dry-run"]) == 0
    assert not root.exists()
    assert commands.main(args) == 0
    manifest = root / install.MANIFEST
    files = {f.relative_to(root).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
             for f in sorted(root.rglob("*")) if f.is_file() and f != manifest}
    assert files == json.loads(manifest.read_text())
    assert "".join(f"{h}  {name}\n" for name, h in files.items()) == (Path(__file__).parent / "golden/opencode.txt").read_text()
    plugin = root / "plugins/ultra-flow/index.js"
    original = plugin.read_bytes()
    plugin.write_text("custom")
    assert commands.main(args) == 1
    assert plugin.read_text() == "custom"
    assert plugin.with_name("index.js.new").read_bytes() == original
    assert commands.main([*args, "--force"]) == 0
    assert plugin.read_bytes() == original


def test_opencode_manifest_symlink(tmp_path):
    root = tmp_path / ".opencode"
    root.mkdir()
    target = tmp_path / "unrelated.json"
    target.write_text("{}")
    try:
        (root / install.MANIFEST).symlink_to(target)
    except OSError:
        pytest.skip("symlinks unavailable")
    assert commands.main(["-C", str(tmp_path), "install", "opencode", "--local"]) == 1
    assert target.read_text() == "{}"
