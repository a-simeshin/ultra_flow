"""uf config set and apply: a tightening applies at once, a relaxation waits for the human's `approve config <nonce>`."""

import json
import os
import re
import tempfile
import tomllib
from datetime import UTC, datetime
from pathlib import Path

from ultra_flow import config, modules, runtimes, state


def pending_file(state_dir: Path) -> Path:
    return state_dir / "runs" / "config-pending.json"


def pending(state_dir: Path) -> dict | None:
    path = pending_file(state_dir)
    return state.read_json(path) if path.is_file() else None


def _parse(raw: str) -> object:
    try:
        return tomllib.loads(f"v = {raw}")["v"]
    except tomllib.TOMLDecodeError:
        return raw  # a bare word such as warn


def _layer(state_dir: Path, user: bool) -> Path:
    return config.user_file() if user else state_dir / "config.toml"


def _nest(key: str, value: object) -> dict:
    out: dict = {}
    node = out
    *parents, last = key.split(".")
    for part in parents:
        node = node.setdefault(part, {})
    node[last] = value
    return out


def _merge(base: dict, extra: dict) -> dict:
    out = dict(base)
    for k, v in extra.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def _toml(data: dict, prefix: tuple[str, ...] = ()) -> str:
    # ponytail: rewrites the layer from its parsed values, so hand-written comments in it are lost
    def key(k: str) -> str:
        return k if re.fullmatch(r"[A-Za-z0-9_-]+", k) else json.dumps(k, ensure_ascii=False)

    paths = []
    if not prefix and "paths" in data:
        data = data.copy()
        paths = data.pop("paths")
    lines = [f"{key(k)} = {json.dumps(v, ensure_ascii=False)}" for k, v in data.items() if not isinstance(v, dict)]
    out = f"[{'.'.join(prefix)}]\n" if prefix and prefix != ("paths",) and lines else ""
    out += "".join(f"{line}\n" for line in lines)
    for k, v in data.items():
        if isinstance(v, dict):
            out += ("\n" if out else "") + _toml(v, (*prefix, key(k)))
    for entry in paths:
        out += "\n[[paths]]\n" + _toml(entry, ("paths",))
    return out


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(_toml(data))
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def tightens(state_dir: Path, key: str, old: object, new: object) -> bool:
    """True when the new value guards at least as much as the old one."""
    if new == old:
        return True
    parts = key.split(".")
    if parts[0] in ("modules", "stacks") and parts[-1] == "mode":
        return config.RANK[new] >= config.RANK[old]
    if parts[0] == "modules" and parts[2:3] == ["params"]:
        relax = modules.discover(state_dir)[parts[1]].relax.get(parts[3])
        if relax and isinstance(old, int | float) and isinstance(new, int | float):
            return new < old if relax == "up" else new > old
        if relax and isinstance(old, list) and isinstance(new, list):  # an exclusion list: adding relaxes
            return set(new) <= set(old) if relax == "up" else set(new) >= set(old)
    return False  # ponytail: a key with no declared direction counts as a relaxation


def _check_key(key: str) -> None:
    if key.split(".")[0] == "network" and key not in ("network.context7", "network.update_check"):
        raise config.ConfigError("use uf profile set network.telemetry true or false")


def _apply(state_dir: Path, key: str, value: object, user: bool) -> Path:
    _check_key(key)
    path = _layer(state_dir, user)
    data = _merge(config._read(path), _nest(key, value))
    config._flatten(data, path, modules.discover(state_dir))  # raises ConfigError on an unknown key or a bad mode
    _write(path, data)
    return path


# Optional provider parameters have no manifest defaults. An unconfigured MCP provider stays idle.
KNOWLEDGE_KEYS = {
    "modules.knowledge-obsidian.params.vaults",
    "modules.knowledge-mcp.params.id",
    "modules.knowledge-mcp.params.spaces",
}


def review_choices(runtime: str) -> list[str]:
    descriptor = runtimes.load_all().get(runtime)
    if descriptor is None:
        raise config.ConfigError(f"unknown runtime: {runtime}")
    if descriptor["agent_model"] == "unverified" or descriptor["models"] == "unverified":
        return []
    return descriptor["models"]


def set_value(state_dir: Path, key: str, raw: str, user: bool = False, *, runtime: str = "claude-code") -> str:
    """Write a tightening, or record a relaxation for approval; the line to print."""
    _check_key(key)
    cfg = config.load(state_dir)
    if key not in cfg and key not in KNOWLEDGE_KEYS and key.split(".")[0] not in config.TABLES | config.SCALARS:
        raise config.ConfigError(f"{key}: unknown key")
    value, old = _parse(raw), cfg.get(key, (None, ""))[0]
    if key == "review.models":
        choices = review_choices(runtime)
        if not isinstance(value, list) or not all(isinstance(m, str) for m in value):
            raise config.ConfigError("review.models: expected a list of model IDs")
        for model in value:
            if model not in choices:
                hint = ", ".join(choices) or "unverified, use [] for the session model"
                raise config.ConfigError(f"review.models: unknown model {model!r} for {runtime} ({hint})")
        path = _apply(state_dir, key, value, user=True)
        return f"uf: {key} = {json.dumps(value)} written to {path}"
    path = _layer(state_dir, user)
    config._flatten(_merge(config._read(path), _nest(key, value)), path, modules.discover(state_dir))
    if tightens(state_dir, key, old, value):
        return f"uf: {key} = {json.dumps(value)} written to {_apply(state_dir, key, value, user)} (tightening)"
    if config.mode(cfg, "approval") == "off":
        _apply(state_dir, key, value, user)
        return f"uf: {key} = {json.dumps(value)} applied without approval: approval is off (see uf config list)"
    record = pending(state_dir) or {"schema_version": state.SCHEMA_VERSION, "nonce": os.urandom(2).hex(), "changes": []}
    record["changes"] = [c for c in record["changes"] if (c["key"], c["user"]) != (key, user)]
    record["changes"].append({"key": key, "value": value, "from": old, "user": user})
    record["requested_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    record.pop("approved", None)
    state.write_json(pending_file(state_dir), record)
    return (f"uf: {key} = {json.dumps(value)} relaxes a guarantee and waits for the human. "
            f"Ask them to type `approve config {record['nonce']}` in chat.")


def approve(state_dir: Path, nonce: str, message: str) -> list[str]:
    """The hook's side: mark the pending relaxation as approved by the human's message, then apply it."""
    record = pending(state_dir)
    if not record or record["nonce"] != nonce.lower():
        raise state.StateError(f"no pending configuration change with nonce {nonce}")
    record["approved"] = {"by": "phrase", "message": message, "at": datetime.now(UTC).isoformat(timespec="seconds")}
    state.write_json(pending_file(state_dir), record)
    return apply(state_dir, nonce)


def apply(state_dir: Path, nonce: str) -> list[str]:
    """Write the pending relaxation; refused unless the hook marked it approved."""
    record = pending(state_dir)
    if not record or record["nonce"] != nonce.lower():
        raise state.StateError(f"no pending configuration change with nonce {nonce}")
    if not record.get("approved"):
        raise state.StateError(f"the relaxation is not approved; the human types `approve config {record['nonce']}` in chat")
    for c in record["changes"]:
        _apply(state_dir, c["key"], c["value"], c["user"])
    pending_file(state_dir).unlink()
    return [c["key"] for c in record["changes"]]
