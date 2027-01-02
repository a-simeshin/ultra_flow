"""Runtime descriptors: src/ultra_flow/runtimes/<id>.toml, validated on load."""

import re
import tomllib
from importlib.resources import files
from pathlib import Path

CANONICAL = {"write", "edit", "multi_edit", "notebook_edit", "agent", "skill", "read", "shell", "plan_exit"}
TRI = {True, False, "unverified"}
LIVE_INSTALL = {"plugin-dir", "zcode-plugin", "codex-hooks", "gemini-extension", "hermes-plugin", "opencode-local", "user-settings", "unverified"}
SPEC = re.compile(r"^\s*(==|!=|<=|>=|<|>|~=)\s*[0-9][0-9A-Za-z.*+-]*\s*$")
SCHEMA: dict[str, type | tuple[type, ...]] = {
    "models": (list, str), "agent_model": str,
    "id": str, "tested": str, "config_dir": str, "config_env": str, "local_dir": str, "command_style": str,
    "namespace": str, "hooks": list, "dialect": str, "hook_form": str, "tool_map": dict, "path_keys": list,
    "hook_timeout_seconds": int, "version_command": list, "on_failure": str, "usage": str, "hooks_in_sandbox": (bool, str), "wait_defaults": dict, "live": dict,
}
CHOICES = {
    "namespace": {"plugin", "flat"},
    "command_style": {"/x", "$x", "/skill:x", "unverified"},
    "hook_form": {"exec", "shell", "python"},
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
    models = data["models"]
    if models != "unverified" and not (isinstance(models, list) and all(isinstance(m, str) and m.strip() for m in models)):
        fail("models", "expected a list of model IDs or 'unverified'")
    if not data["agent_model"].strip():
        fail("agent_model", "expected a model selection mechanism or 'unverified'")
    for key, allowed in CHOICES.items():
        if data[key] not in allowed:
            fail(key, f"{data[key]!r} not in {sorted(allowed)}")
    if data["hooks_in_sandbox"] not in TRI:
        fail("hooks_in_sandbox", "true, false or 'unverified'")
    if not all(SPEC.match(part) for part in data["tested"].split(",")):
        fail("tested", f"{data['tested']!r} is not a version range")
    live = data["live"]
    if not (isinstance(live.get("run"), list) and all(isinstance(a, str) for a in live["run"])
            and isinstance(live.get("home_env"), str) and live.get("install") in LIVE_INSTALL):
        fail("live", f"expected run (argv list), home_env (str) and install in {sorted(LIVE_INSTALL)}")
    if live["run"] and "{prompt}" not in live["run"]:
        fail("live.run", "needs {prompt}")
    bad = {v for v in data["tool_map"].values() if v not in CANONICAL}
    if bad:
        fail("tool_map", f"unknown canonical names {sorted(bad)}")
    return data


FACT_STATUS = {"verified", "unverified", "false"}
FACTS = ("skill_hookable", "expansion_hookable", "composition", "loop_events", "subagents", "parallel_isolation",
         "engine", "headless", "tier_m", "usage", "hooks_in_sandbox", "teammate_enable")
REQUIREMENTS = ("block", "artifact", "prompt_text")
EVIDENCE = re.compile(r"^(bench/results/live-[a-z0-9-]+\.json#\S+|https://\S+)$")
SUPPORT = {"full", "conditional", "unsupported"}


def fact_problems(data: dict) -> list[str]:
    """E7 facts in [facts]: each a status with evidence when verified; `full` support needs all three requirements verified."""
    facts = data.get("facts")
    if not isinstance(facts, dict):
        return ["facts: missing"]
    problems = []
    if facts.get("status") not in SUPPORT:
        problems.append(f"facts.status: {facts.get('status')!r} not in {sorted(SUPPORT)}")
    req = facts.get("requirements") if isinstance(facts.get("requirements"), dict) else {}
    entries = [(k, facts.get(k)) for k in FACTS] + [(f"requirements.{k}", req.get(k)) for k in REQUIREMENTS]
    for key, fact in entries:
        if not isinstance(fact, dict):
            problems.append(f"facts.{key}: missing")
        elif fact.get("status") not in FACT_STATUS:
            problems.append(f"facts.{key}: status {fact.get('status')!r} not in {sorted(FACT_STATUS)}")
        elif fact["status"] != "unverified" and not EVIDENCE.match(str(fact.get("evidence", ""))):
            problems.append(f"facts.{key}: {fact['status']} needs evidence (bench/results/live-<id>.json#<scenario> or a docs URL)")
    if facts.get("status") == "full" and any(not isinstance(req.get(k), dict) or req[k].get("status") != "verified" for k in REQUIREMENTS):
        problems.append("facts.status: full needs block, artifact and prompt_text verified")
    return problems


def validate_dir(folder: Path | None = None) -> dict[str, list[str]]:
    """Every descriptor in the folder: schema errors and fact problems, by file name."""
    out = {}
    for path in sorted((folder or _dir()).glob("*.toml")):
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        try:
            validate(data, path.name)
            schema = []
        except DescriptorError as e:
            schema = [str(e)]
        out[path.name] = schema + fact_problems(data)
    return out


def _dir() -> Path:
    return Path(str(files("ultra_flow") / "runtimes"))


def load_file(path: Path) -> dict:
    return validate(tomllib.loads(path.read_text(encoding="utf-8")), path.name)


def load(runtime_id: str) -> dict:
    return load_file(_dir() / f"{runtime_id}.toml")


def load_all() -> dict[str, dict]:
    return {p.stem: load_file(p) for p in sorted(_dir().glob("*.toml"))}
