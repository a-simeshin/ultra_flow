"""Modules: every capability is a module.toml; modes block, warn, off."""

import json
import tomllib
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from importlib.resources import files
from pathlib import Path

from ultra_flow import state
from ultra_flow.hooks.event import KINDS
from ultra_flow.packs import Pack, installed

EVENTS = KINDS | {"task_end", "change_end"}
MODES = {"block", "warn", "off"}
ALWAYS_BLOCK = {"protected-state"}  # it guards the guard


class ModuleError(ValueError):
    pass


@dataclass(frozen=True)
class Manifest:
    id: str
    description: str
    events: tuple[str, ...]
    command: tuple[str, ...]
    path: Path
    scope: tuple[str, ...] = ("**",)
    params: dict = field(default_factory=dict)
    fail: str = "closed"
    default_mode: str = "block"
    core: bool = False
    fixtures: tuple[str, ...] = ()
    pack: Pack | None = None
    relax: dict = field(default_factory=dict)  # param name -> "up" or "down": the direction that relaxes it
    kind: str = "gate"  # "provider": a knowledge source with operations search, fetch and version


def load(path: Path) -> Manifest:
    try:
        d = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ModuleError(f"{path}: {exc}") from exc

    def fail(why: str) -> None:
        raise ModuleError(f"{path}: {why}")

    if d.get("kind", "gate") not in ("gate", "provider"):
        fail("kind: 'gate' or 'provider'")
    if d.get("kind") == "provider":
        d.setdefault("events", [])
    for key in ("id", "description", "events", "command"):
        if key not in d:
            fail(f"{key}: missing")
    if d.get("kind") == "provider" and d["events"]:
        fail("events: a provider answers uf context and subscribes to no events")
    unknown = set(d["events"]) - EVENTS
    if unknown:
        fail(f"events: unknown {sorted(unknown)}")
    if d.get("fail", "closed") not in ("closed", "open"):
        fail("fail: 'closed' or 'open'")
    if d.get("default_mode", "block") not in MODES:
        fail(f"default_mode: one of {sorted(MODES)}")
    if not d["command"] or not all(isinstance(a, str) for a in d["command"]):
        fail("command: a non-empty argv list")
    params, relax = {}, {}
    for name, value in d.get("params", {}).items():  # a plain value, or a table {default, relax}
        if isinstance(value, dict):
            if "default" not in value or value.get("relax", "up") not in ("up", "down"):
                fail(f"params.{name}: a table needs default and relax = 'up' or 'down'")
            value, relax[name] = value["default"], value.get("relax", "up")
        params[name] = value
    return Manifest(
        id=d["id"], description=d["description"], events=tuple(d["events"]), command=tuple(d["command"]), path=path,
        scope=tuple(d.get("scope", ["**"])), params=params, relax=relax, fail=d.get("fail", "closed"),
        default_mode=d.get("default_mode", "block"), core=bool(d.get("core", False)), fixtures=tuple(d.get("fixtures", [])),
        kind=d.get("kind", "gate"),
    )


def builtin_dir() -> Path:
    return Path(str(files("ultra_flow") / "modules"))


def discover(project_state: Path | None = None, packs: list[Path] | None = None) -> dict[str, Manifest]:
    locked = installed(project_state) if project_state and packs is None else {}
    if packs is None:
        packs = list(locked)
    roots = [builtin_dir(), *(packs or []), *([project_state / "modules"] if project_state else [])]
    found: dict[str, Manifest] = {}
    for root in roots:
        for path in sorted(root.glob("*/module.toml")):
            m = load(path)
            if m.id in found:
                raise ModuleError(f"module id {m.id!r} is defined twice: {found[m.id].path} and {path}")
            if root in locked:
                m = replace(m, pack=locked[root], default_mode="off")
            found[m.id] = m
    if project_state and "ponytail" in found:
        from ultra_flow import coexist

        # Only the repository counts, not this machine's plugins: the default enters the config hash an approval
        # binds to, so a teammate or a runtime with another HOME must see the same mode.
        descriptors, _ = coexist.load(project_state.parent)
        if "ponytail" in descriptors and coexist._on_disk(project_state.parent, descriptors["ponytail"]["detect"]):
            found["ponytail"] = replace(found["ponytail"], default_mode="warn")
    return found


def evaluate(m: Manifest, mode: str, run: Callable[[], dict], report: Path | None) -> dict | None:
    """Apply the mode to one module. Returns a blocking verdict or None. Under off, run is never called."""
    if mode == "off":
        return None
    verdict = run()
    if verdict.get("verdict") != "fail":
        return None
    if mode == "block":
        return verdict
    if report is not None:
        state.ensure_runs_dir(report.parent)
        with report.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps({"module": m.id, "mode": "warn", **verdict}, ensure_ascii=False) + "\n")
    return None


def report_path(project_state: Path, change: str) -> Path:
    return state.runs_dir(project_state) / f"report-{change}.jsonl"
