"""Runtime descriptors: src/ultra_flow/runtimes/<id>.toml, validated on load."""

import re
import tomllib
from importlib.resources import files
from pathlib import Path

CANONICAL = {"write", "edit", "multi_edit", "notebook_edit", "agent", "skill", "read", "shell", "plan_exit"}
TRI = {True, False, "unverified"}
SPEC = re.compile(r"^\s*(==|!=|<=|>=|<|>|~=)\s*[0-9][0-9A-Za-z.*+-]*\s*$")
SCHEMA: dict[str, type | tuple[type, ...]] = {
    "id": str, "tested": str, "config_dir": str, "config_env": str, "local_dir": str, "command_style": str,
    "namespace": str, "hooks": list, "dialect": str, "hook_form": str, "tool_map": dict, "path_keys": list,
    "hook_timeout_seconds": int, "version_command": list, "on_failure": str, "usage": str, "hooks_in_sandbox": (bool, str), "wait_defaults": dict,
}
CHOICES = {
    "namespace": {"plugin", "flat"},
    "command_style": {"/x", "$x", "/skill:x", "unverified"},
    "hook_form": {"exec", "shell"},
    "usage": {"transcript", "headless-json", "otel", "gateway", "none", "unverified"},
}


class DescriptorError(ValueError):
    pass


def validate(data: dict, source: str) -> dict:
    def fail(key: str, why: str) -> None:
        raise DescriptorError(f"{source}: {key}: {why}")

    for key, kind in SCHEMA.items():
        if key not in data:
            fail(key, "missing")
        if not isinstance(data[key], kind):
            fail(key, f"expected {kind}")
    for key, allowed in CHOICES.items():
        if data[key] not in allowed:
            fail(key, f"{data[key]!r} not in {sorted(allowed)}")
    if data["hooks_in_sandbox"] not in TRI:
        fail("hooks_in_sandbox", "true, false or 'unverified'")
    if not all(SPEC.match(part) for part in data["tested"].split(",")):
        fail("tested", f"{data['tested']!r} is not a version range")
    bad = {v for v in data["tool_map"].values() if v not in CANONICAL}
    if bad:
        fail("tool_map", f"unknown canonical names {sorted(bad)}")
    return data


def _dir() -> Path:
    return Path(str(files("ultra_flow") / "runtimes"))


def load_file(path: Path) -> dict:
    return validate(tomllib.loads(path.read_text(encoding="utf-8")), path.name)


def load(runtime_id: str) -> dict:
    return load_file(_dir() / f"{runtime_id}.toml")


def load_all() -> dict[str, dict]:
    return {p.stem: load_file(p) for p in sorted(_dir().glob("*.toml"))}
