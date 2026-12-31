import json
import tomllib
from pathlib import Path

import pytest

from ultra_flow import cli, modules, state
from ultra_flow.modules import protocol

FIXTURE = Path(__file__).parent / "fixtures/packs/acme-rules"


@pytest.fixture
def installed(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    Path(".ultra_flow").mkdir()
    assert cli.main(["pack", "add", str(FIXTURE)]) == 0
    assert "uf trust" in capsys.readouterr().out
    return tmp_path / "cache/ultra_flow/packs/acme-rules/1.0"


def digest(root):
    return state.content_hash([p for p in root.rglob("*") if p.is_file()], root=root)


def test_add_list_remove(installed, capsys):
    lock = Path(".ultra_flow/uf.lock")
    assert tomllib.loads(lock.read_text())["packs"] == [
        {"name": "acme-rules", "version": "1.0", "source": str(FIXTURE), "sha256": digest(FIXTURE), "third_party": True}
    ]
    assert digest(installed) == digest(FIXTURE)
    assert cli.main(["pack", "list"]) == 0
    assert "acme-rules" in capsys.readouterr().out
    assert cli.main(["modules", "--json"]) == 0
    row = next(r for r in json.loads(capsys.readouterr().out) if r["id"] == "acme")
    assert row["source"] == str(installed / "modules/acme/module.toml")
    assert row["mode"] == "off"
    assert cli.main(["pack", "remove", "acme-rules"]) == 0
    assert "acme" not in modules.discover(Path(".ultra_flow"))


def test_pack_commands_stay_off(installed, capsys):
    Path(".ultra_flow/config.toml").write_text('[modules.acme]\nmode = "block"\n')
    assert cli.main(["config", "list"]) == 0
    line = next(s for s in capsys.readouterr().out.splitlines() if s.startswith("modules.acme.mode"))
    assert "third-party" in line and '"off"' in line
    m = modules.discover(Path(".ultra_flow"))["acme"]
    assert protocol.run(m, {}, Path.cwd())["verdict"] == "fail"
    assert not Path("executed").exists()


@pytest.mark.parametrize("args", [["modules"], ["config", "list"], ["pack", "list"]])
def test_changed_cache_is_refused(installed, capsys, args):
    (installed / "pack.toml").write_text("changed")
    assert cli.main(args) == 1
    error = capsys.readouterr().err
    assert digest(FIXTURE) in error and digest(installed) in error
