import json
import subprocess
import tomllib
from importlib.resources import files
from pathlib import Path

import pytest

from ultra_flow import runtimes

PACKAGED = Path(str(files("ultra_flow") / "runtimes"))


def test_every_packaged_descriptor_loads():
    loaded = runtimes.load_all()
    assert {"claude-code", "codex", "gemini", "gigacode"} <= set(loaded)


def test_missing_key_names_the_key(tmp_path):
    data = tomllib.loads((PACKAGED / "claude-code.toml").read_text())
    del data["tool_map"]
    with pytest.raises(runtimes.DescriptorError, match="tool_map: missing"):
        runtimes.validate(data, "broken.toml")


def test_bad_range_and_canonical_name_fail():
    data = runtimes.load("gigacode")
    with pytest.raises(runtimes.DescriptorError, match="tested"):
        runtimes.validate({**data, "tested": "latest"}, "x.toml")
    with pytest.raises(runtimes.DescriptorError, match="tool_map"):
        runtimes.validate({**data, "tool_map": {"write_file": "scribble"}}, "x.toml")


def test_write_tools_map_to_canonical_names():
    assert runtimes.load("claude-code")["tool_map"]["Write"] == "write"
    assert runtimes.load("gigacode")["tool_map"]["write_file"] == "write"
    assert runtimes.load("gigacode")["tool_map"]["replace"] == "edit"


def test_uf_runtimes_json():
    out = subprocess.run(["uf", "runtimes", "--json"], capture_output=True, text=True, check=True).stdout
    assert {r["id"] for r in json.loads(out)} == {"claude-code", "codex", "gemini", "gigacode", "hermes", "opencode", "qwen-code", "zcode"}
