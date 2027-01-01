import os
import shutil
from pathlib import Path

import pytest

from ultra_flow import modules, stacks
from ultra_flow.commands import main
from ultra_flow.modules import protocol
from ultra_flow.scan.tokens import find, load_rules

PACKS = Path(__file__).resolve().parents[1] / "packs"
TYPESCRIPT = PACKS / "uf-typescript"
PACK = PACKS / "uf-react-native"


@pytest.mark.parametrize("pack,expected", [(TYPESCRIPT, "uf-typescript"), (PACK, "uf-typescript, uf-react-native")])
def test_detect_react_native_pack(tmp_path, capsys, pack, expected):
    root = shutil.copytree(pack / "fixtures/passing", tmp_path / "project")
    state = root / ".ultra_flow"
    state.mkdir()
    for layer in (TYPESCRIPT, PACK):
        assert main(["-C", str(root), "pack", "add", str(layer)]) == 0
    capsys.readouterr()
    assert main(["-C", str(root), "stack", "detect"]) == 0
    assert capsys.readouterr().out.strip() == f".: {expected}"
    source = "jest.mock('camera'); screen.UNSAFE_getByType(Camera); screen.UNSAFE_getByProps(props)"
    hits = find("example.test.tsx", source, [1], load_rules(state))
    assert [hit.text for hit in hits] == ["jest.mock", "UNSAFE_getByType", "UNSAFE_getByProps"]


def test_layered_commands():
    stack = stacks.load(TYPESCRIPT, PACK)
    assert stack["grammar"]["package"] == "tree-sitter-typescript"
    assert "prettier" in stack["validators"]
    for commands in (stack["commands"], stack["commands"]["windows"]):
        assert "prettier" in commands["format"]
        assert commands["lint"][-2:] == ["expo", "lint"]
        assert commands["check"]["full"] == commands["test"]
        for command in commands["check"].values():
            assert "--reporters=jest-junit" in command


def test_doctor_checks_both_fixtures(tmp_path, capsys):
    if not shutil.which("npm"):
        pytest.skip("Install npm to run Jest")
    pack = shutil.copytree(PACK, tmp_path / "pack")
    assert main(["doctor", "--stack", str(pack)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "check.fast failing: fail", "check.fast passing: pass",
        "check.full failing: fail", "check.full passing: pass",
    ]
    assert not list(pack.rglob("junit.xml"))
    fixtures = pack / "fixtures"
    shutil.copyfile(fixtures / "passing/src/example.js", fixtures / "failing/src/example.js")
    assert main(["doctor", "--stack", str(pack)]) == 1
    assert "failing: unexpected exit 0" in capsys.readouterr().err


@pytest.mark.parametrize("name,args,path", [
    ("expo-lint", "expo lint", "src/example.tsx"),
    ("expo-doctor", "expo-doctor", "package.json"),
])
def test_task_end_validator(tmp_path, monkeypatch, name, args, path):
    assert name in stacks.load(PACK)["validators"]
    module = modules.load(PACK / "modules" / name / "module.toml")
    assert module.events == ("task_end",)
    # Isolate the protocol from Expo Doctor's live dependency directory.
    if os.name == "nt":
        (tmp_path / "npx.cmd").write_text("@echo off\necho %* 1>&2\nexit /b %RESULT%\n")
    else:
        npx = tmp_path / "npx"
        npx.write_text('#!/bin/sh\necho "$*" >&2\nexit "$RESULT"\n')
        npx.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])
    request = protocol.request(module, {"kind": "task_end"}, tmp_path, None, None, "block", [path])
    if name == "expo-lint":
        package = tmp_path / "package.json"
        package.write_text("{}")
        result = protocol.call(module, request, tmp_path, strict=True)
        assert result["verdict"] == "fail" and "Configure ESLint" in result["reason"]
        assert package.read_text() == "{}"
        package.write_text('{"scripts":{"lint":"expo lint"}}')
        (tmp_path / "eslint.config.js").touch()
    for code, want in (("0", "pass"), ("1", "fail")):
        monkeypatch.setenv("RESULT", code)
        result = protocol.call(module, request, tmp_path, strict=True)
        assert result["verdict"] == want, result
        if want == "fail":
            assert result["reason"] == f"--no -- {args}"
