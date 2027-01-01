"""The team's selected principles in .ultra_flow/principles.toml: schema, reading, an atomic writer and its hash."""

import tomllib
from pathlib import Path

from ultra_flow import state
from ultra_flow.principles.registry import PRINCIPLES

FILE = "principles.toml"
SCHEMA_VERSION = 1
MODES = {"block", "warn", "off"}
IDS = {p.id for p in PRINCIPLES}


def path(state_dir: Path) -> Path:
    return state_dir / FILE


def read(state_dir: Path) -> dict:
    p = path(state_dir)
    return tomllib.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def validate(data: dict) -> list[str]:
    problems = [] if data.get("schema_version") == SCHEMA_VERSION else [f"schema_version: must be {SCHEMA_VERSION}"]
    for pid, entry in data.get("principles", {}).items():
        if pid not in IDS:
            problems.append(f"principles.{pid}: unknown principle")
            continue
        if not isinstance(entry.get("enabled"), bool):
            problems.append(f"principles.{pid}.enabled: true or false")
        if entry.get("mode") not in MODES:
            problems.append(f"principles.{pid}.mode: one of {sorted(MODES)}")
        for key in ("selected_by", "selected_at"):
            if not isinstance(entry.get(key), str):
                problems.append(f"principles.{pid}.{key}: a string")
    markers = data.get("b11", {}).get("allow_markers", [])
    if not isinstance(markers, list) or not all(isinstance(m, str) and m.strip() for m in markers):
        problems.append("b11.allow_markers: a list of non-empty strings")
    b1 = data.get("b1", {})
    if not isinstance(b1.get("limit", 200), int) or b1.get("limit", 200) <= 0:
        problems.append("b1.limit: a positive integer")
    if not isinstance(b1.get("exclude", []), list) or not all(isinstance(g, str) for g in b1.get("exclude", [])):
        problems.append("b1.exclude: a list of globs")
    if not isinstance(b1.get("count_tests", False), bool):
        problems.append("b1.count_tests: true or false")
    return problems


def write(state_dir: Path, data: dict) -> None:
    from ultra_flow.config_set import _write

    problems = validate(data)
    if problems:
        raise ValueError(f"{FILE}: {'; '.join(problems)}")
    _write(path(state_dir), data)


def digest(state_dir: Path) -> str:
    """The LF-normalised content hash approvals bind to; empty when the project has no principles.toml."""
    p = path(state_dir)
    return state.content_hash([p]) if p.is_file() else ""


def _ids(ids: list[str]) -> str:
    if len(ids) < 2:
        return ids[0] if ids else "none"
    return ", ".join(ids[:-1]) + " and " + ids[-1]


def summary(state_dir: Path) -> str:
    """`Principles: <n> enabled, <ids> disabled[, <ids> warn]`; a principle the file does not list keeps its default."""
    defaults = not path(state_dir).is_file()
    entries = read(state_dir).get("principles", {})
    disabled, warn = [], []
    enabled = 0
    for p in PRINCIPLES:
        entry = entries.get(p.id, {})
        if not entry.get("enabled", p.default_mode != "off"):
            disabled.append(p.id)
            continue
        enabled += 1
        if entry.get("mode", p.default_mode) == "warn":
            warn.append(p.id)
    line = f"Principles: {enabled} enabled, {_ids(disabled)} disabled"
    if warn:
        line += f", {_ids(warn)} warn"
    return line + (" (defaults)" if defaults else "")
