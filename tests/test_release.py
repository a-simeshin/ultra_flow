import json
import shutil
from pathlib import Path

from ultra_flow.cli import main

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = "src/ultra_flow/adapters/claude-code/.claude-plugin/plugin.json"


def test_release_check_passes_on_this_repo():
    assert main(["-C", str(ROOT), "release", "--check", "--skip-suites"]) == 0


def test_one_manifest_off_fails(tmp_path, capsys):
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    plugin = tmp_path / PLUGIN
    plugin.parent.mkdir(parents=True)
    plugin.write_text(json.dumps({**json.loads((ROOT / PLUGIN).read_text()), "version": "9.9.9"}))
    assert main(["-C", str(tmp_path), "release", "--check"]) == 1
    assert f"{PLUGIN}: 9.9.9" in capsys.readouterr().err
