"""Layered settings: package defaults, profile, user, project. Every value knows its source."""

import hashlib
import json
import os
import sys
import tomllib
from pathlib import Path

from ultra_flow import modules
from ultra_flow.modules import testing

RANK = {"off": 0, "warn": 1, "block": 2}
TABLES = {"review", "approval", "stuck", "locate", "language", "wait", "update", "forge", "b6", "b9", "sources", "env", "network", "preset", "team", "knowledge", "worktrees", "check", "tests", "done", "visual", "infra"}
SCALARS = {"profile", "uf_version", "okf_path", "shell", "bootstrap"}


class ConfigError(ValueError):
    pass


def user_file() -> Path:
    if sys.platform == "win32" and not os.environ.get("XDG_CONFIG_HOME"):
        return Path(os.environ.get("APPDATA", Path.home() / "AppData/Roaming")) / "ultra_flow/config.toml"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "ultra_flow/config.toml"


def _read(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{path}: {exc}") from exc


def user_okf_path() -> Path | None:
    data = _read(user_file())
    knowledge = data.get("knowledge", {})
    base = knowledge.get("user_base") if isinstance(knowledge, dict) else None
    if isinstance(base, str) and base.strip():
        return Path(base.strip()).expanduser()
    value = data.get("okf_path")
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{user_file()}: okf_path must be a non-empty string")
    return Path(value).expanduser()


def _flatten(data: dict, path: Path, known: dict[str, modules.Manifest]) -> dict:
    flat = {}
    for key, value in data.items():
        if key in SCALARS or (key == "paths" and isinstance(value, list)):
            flat[key] = value
        elif key == "tracker" and isinstance(value, dict):
            for name, setting in value.items():
                if name == "local" and isinstance(setting, dict):
                    flat |= {f"tracker.local.{k}": v for k, v in setting.items()}
                else:
                    flat[f"tracker.{name}"] = setting
        elif key in TABLES and isinstance(value, dict):
            flat |= {f"{key}.{k}": v for k, v in value.items()}
        elif key == "stacks" and isinstance(value, dict):
            for name, table in value.items():
                if not isinstance(table, dict) or set(table) != {"mode"} or table["mode"] not in ("off", "warn", "block"):
                    raise ConfigError(f"{path}: stacks.{name}: expected mode off, warn or block")
                flat[f"stacks.{name}.mode"] = table["mode"]
        elif key == "modules" and isinstance(value, dict):
            for mid, table in value.items():
                if mid not in known:
                    raise ConfigError(f"{path}: modules.{mid}: unknown module")
                for k, v in table.items():
                    if k == "mode":
                        if v not in modules.MODES:
                            raise ConfigError(f"{path}: modules.{mid}.mode: {v!r} is not one of {sorted(modules.MODES)}")
                        if mid in modules.ALWAYS_BLOCK and v != "block":
                            raise ConfigError(f"{path}: modules.{mid}.mode: {mid} guards uf state and always blocks")
                        flat[f"modules.{mid}.mode"] = v
                    elif k == "params" and isinstance(v, dict):
                        flat |= {f"modules.{mid}.params.{p}": pv for p, pv in v.items()}
                    else:
                        raise ConfigError(f"{path}: modules.{mid}.{k}: unknown key")
        else:
            raise ConfigError(f"{path}: {key}: unknown key")
    return flat


    return None


def load(state: Path | None, project_only: bool = False) -> dict[str, tuple[object, str]]:
    known = modules.discover(state)
    merged: dict[str, tuple[object, str]] = {"stuck.max_failures": (3, "default")}
    for m in known.values():
        merged[f"modules.{m.id}.mode"] = (m.default_mode, "default")
        merged |= {f"modules.{m.id}.params.{k}": (v, "default") for k, v in m.params.items()}
    if state and (state / "stacks").is_dir():
        for path in (state / "stacks").glob("*/stack.toml"):
            merged[f"stacks.{path.parent.name}.mode"] = ("warn", "default")
    project_file = state / "config.toml" if state else None
    user = {} if project_only else _flatten(_read(user_file()), user_file(), known)
    project = _flatten(_read(project_file), project_file, known) if project_file else {}
    name = project.get("profile", user.get("profile"))
    if name:
        from ultra_flow import profiles

        try:
            data, sources = profiles.settings(state, name)
        except profiles.ProfileError as exc:
            raise ConfigError(str(exc)) from exc
        flat = _flatten(data, profiles.find(state, name), known)
        merged |= {k: (v, sources.get(k, f"profile:{name}")) for k, v in flat.items()}
    merged |= {k: (v, "user") for k, v in user.items()}
    merged |= {k: (v, "project") for k, v in project.items()}
    # Personal reviewer choices must not change project approval hashes.
    merged.pop("review.models", None)
    if not project_only:
        models = user.get("review.models", [])
        if not isinstance(models, list) or not all(isinstance(m, str) and m.strip() for m in models):
            raise ConfigError(f"{user_file()}: review.models must be a list of model IDs")
        merged["review.models"] = (models, "user" if "review.models" in user else "default")
    # Only an explicit user answer counts as consent, even inside a project.
    merged["network.telemetry"] = (user["network.telemetry"] is True, "user") if "network.telemetry" in user else (False, "default")
    for m in known.values():
        key = f"modules.{m.id}.mode"
        if merged[key][0] == "block" and state and not m.path.is_relative_to(modules.builtin_dir()) and not testing.passed(state, m):
            merged[key] = ("warn", f"{merged[key][1]}; block refused until uf module test {m.id} passes")
        if m.pack:
            label = "third-party pack" if m.pack.third_party else "pack"
            merged[f"modules.{m.id}.mode"] = ("off", f"{label}:{m.pack.name}")
    if state:
        for key, (value, source) in merged.items():
            if key.startswith("stacks.") and value == "block":
                from ultra_flow.stacks.local import passed

                if not passed(state, key.removeprefix("stacks.").removesuffix(".mode")):
                    merged[key] = ("warn", f"{source}; block refused until uf doctor passes the stack fixtures")
    return merged


def product(state: Path | None, name: str | None = None) -> tuple[str, list[str] | None, list[str]]:
    """What B1 counts under a profile (default: the selected one): product kind, product globs (None: every file), exclude globs."""
    name = name or load(state).get("profile", (None,))[0]
    if not name:
        return "software", None, []
    from ultra_flow import profiles

    data, _ = profiles.resolve(state, name)
    value = data.get("product") or name
    return (value, None, data.get("exclude", [])) if isinstance(value, str) else ("software", value, data.get("exclude", []))


def mode(cfg: dict, module_id: str) -> str:
    return cfg[f"modules.{module_id}.mode"][0]


def weakened(state: Path | None, cfg: dict, t=str) -> str | None:
    weak = [f"{m.id} {mode(cfg, m.id)}" for m in modules.discover(state).values()
            if RANK[mode(cfg, m.id)] < RANK[m.default_mode]]
    return t("Weakened guarantees: {weak}").format(weak=", ".join(weak)) if weak else None


def config_hash(state: Path) -> str:
    effective = {k: v for k, (v, _) in load(state, project_only=True).items()}
    return hashlib.sha256(json.dumps(effective, sort_keys=True).encode()).hexdigest()


def path_entries(state: Path) -> dict[Path, dict]:
    """Directory mappings coexist with the glob entries used by formatting and checks."""
    entries = {}
    for entry in _read(state / "config.toml").get("paths", []):
        if not isinstance(entry, dict) or "path" not in entry:
            continue
        name = entry["path"]
        if not isinstance(name, str) or not name or Path(name).anchor or ".." in Path(name).parts:
            raise ConfigError(f"[[paths]]: expected a repository-relative path, got {name!r}")
        names = entry.get("stacks", [])
        if not isinstance(names, list) or not all(isinstance(s, str) for s in names):
            raise ConfigError(f"[[paths]] {name}: stacks must be a list of strings")
        entries[Path(name)] = entry
    return entries
