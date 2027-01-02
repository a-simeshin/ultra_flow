"""When uf or a hook fails: error logs with ids, the ULTRA_FLOW=off trace, and uf bug drafts. uf sends nothing."""

import argparse
import json
import os
import platform
import secrets
import sys
import traceback
from datetime import UTC, datetime
from pathlib import Path

from ultra_flow import __version__, config, journal, state
from ultra_flow import project as project_
from ultra_flow.hooks import session
from ultra_flow.hooks.event import WRITES, Event, Verdict

REPO = "a-simeshin/ultra_flow"
REPEATS = 3  # the same error this many times in a row proposes uf bug


def errors_dir(state_dir: Path) -> Path:
    return state.runs_dir(state_dir) / "errors"


def _project(event: Event | None, payload: dict) -> project_.Project | None:
    if event is not None:
        return project_.resolve(event)
    return project_.find(Path(payload.get("cwd") or os.getcwd()))


def _inside(payload: dict) -> bool:
    """A uf project on the path from the hook's cwd, found by its marker directory alone."""
    cwd = payload.get("cwd")
    start = Path(cwd if isinstance(cwd, str) and cwd else os.getcwd()).resolve()
    return any((d / project_.STATE).is_dir() for d in (start, *start.parents))


def format_changed(runtime: str, name: str, payload: dict, problems: list[str]) -> list[Verdict]:
    """The hook input lacks a field uf reads: deny product writes inside a uf project, stay silent on other events."""
    cwd = payload.get("cwd") or payload.get("new_cwd")
    try:
        project = project_.find(Path(cwd if isinstance(cwd, str) and cwd else os.getcwd()))
        if project:
            state.ensure_runs_dir(state.runs_dir(project.state))
            session.mismatch(project.state, runtime).touch()
    except OSError:
        pass  # a failed marker write must not mask a denial
    if name not in ("pre_tool_call", "BeforeTool") and (name != "PreToolUse" or not _inside(payload)):
        return []
    return [Verdict("deny", f"uf: {runtime} changed the hook format (missing or mistyped: {', '.join(problems)}), "
                            "uf cannot check this action: run `uf update` or set ULTRA_FLOW=off for now")]


def handle(exc: BaseException, runtime: str, name: str, event: Event | None, payload: dict) -> list[Verdict]:
    """A hook crashed: block product writes inside a uf project, stay silent otherwise."""
    write = event.kind == "pre_tool" and event.tool in WRITES if event else name in ("PreToolUse", "BeforeTool", "pre_tool", "pre_tool_call")
    try:
        p = _project(event, payload)
    except Exception:  # noqa: BLE001  the project cannot be read: fall back to the marker directory on the path
        p = None
    if not write:
        return []
    if p is None:
        if not _inside(payload):
            return []
        return [Verdict("deny", f"uf: internal error ({exc.__class__.__name__}); the project state cannot be read. "
                                "Run `uf doctor`, or set ULTRA_FLOW=off to work without gates")]
    error_id = secrets.token_hex(4)
    log = errors_dir(p.state) / f"{error_id}.log"
    try:
        state.ensure_runs_dir(log.parent.parent)
        log.parent.mkdir(exist_ok=True)
        tb = traceback.extract_tb(exc.__traceback__)
        log.write_text("\n".join([
            f"id: {error_id}", f"at: {datetime.now(UTC).isoformat(timespec='seconds')}", f"uf: {__version__}",
            f"python: {platform.python_version()}", f"platform: {platform.platform()}", f"runtime: {runtime}",
            f"event: {event.kind if event else name}", f"tool: {event.tool if event else 'unknown'}",
            f"error: {exc.__class__.__name__}", "traceback:", *traceback.format_list(tb),
        ]) + "\n", encoding="utf-8", newline="\n")  # no tool input, file contents or prompts
        _count(p.state, f"{exc.__class__.__name__}@{tb[-1].filename}:{tb[-1].lineno}" if tb else exc.__class__.__name__, error_id)
        where = p.rel(log)
    except OSError:
        where = "(the log could not be written)"
    return [Verdict("deny", f"uf: internal error {error_id} ({exc.__class__.__name__}: {exc}), see {where}. "
                            "Run `uf doctor`, or set ULTRA_FLOW=off to work without gates")]


def _count(state_dir: Path, signature: str, error_id: str) -> None:
    path = errors_dir(state_dir) / "count.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    count = data.get("count", 0) + 1 if data.get("signature") == signature else 1
    path.write_text(json.dumps({"signature": signature, "count": count, "last": error_id}), encoding="utf-8")


def repeated(state_dir: Path) -> str | None:
    """The id of the last error when the same error happened REPEATS times in a row."""
    path = errors_dir(state_dir) / "count.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    return data.get("last") if data.get("count", 0) >= REPEATS else None


def ungated(event: Event) -> None:
    """ULTRA_FLOW=off: record each write in the journal of every open change, so CI can list ungated edits."""
    if event.kind != "pre_tool" or event.tool not in WRITES:
        return
    target = project_.target(event)
    p = project_.find(target.parent) if target else None
    if p is None:
        return
    for change in journal.open_changes(p.state):
        journal.append(p.state, change, "ultra_flow_off", tool=event.tool, path=p.rel(target))


def version_shim(event: Event) -> Verdict | None:
    """The running uf is outside the project's uf_version: deny product writes with the install command, tell other events."""
    from ultra_flow.update_sources import matches

    p = project_.resolve(event)
    spec = p and config.load(p.state).get("uf_version", (None,))[0]
    if not spec or matches(__version__, str(spec)):
        return None
    install = f'uv tool install "ultra-flow{spec}"'
    if event.kind == "pre_tool" and event.tool in WRITES:
        return Verdict("deny", f"uf: this project needs uf {spec}, running {__version__}; product writes stay blocked.\n"
                               f"**Next**\nRun `{install}` (or set ULTRA_FLOW=off to work without gates).")
    if event.kind in ("session_start", "prompt"):
        return Verdict("context", context=f"uf: this project needs uf {spec}, running {__version__}: run `{install}`; "
                                          "product writes are blocked until then.")
    return None


def add_bug(p: argparse.ArgumentParser) -> None:
    p.add_argument("--error", metavar="ID", help="the error to report (default: the latest)")


def bug(args: argparse.Namespace) -> int:
    p = project_.find(Path(args.project))
    logs = sorted(errors_dir(p.state).glob("*.log"), key=lambda f: f.stat().st_mtime) if p else []
    if args.error:
        logs = [f for f in logs if f.stem == args.error]
    if not logs:
        print("uf: no recorded uf error" + (f" {args.error}" if args.error else ""), file=sys.stderr)
        return 1
    log = logs[-1]
    draft = "\n".join([
        f"## uf internal error {log.stem}", "",
        f"- uf: {__version__}", f"- Python: {platform.python_version()}", f"- OS: {platform.platform()}", "",
        "```", log.read_text(encoding="utf-8").rstrip(), "```", "",
    ])
    out = log.with_suffix(".md")
    out.write_text(draft, encoding="utf-8", newline="\n")
    print(draft)
    print(f"Draft saved to {p.rel(out)}. uf sends nothing; to file it, run:")
    print(f'gh issue create --repo {REPO} --title "uf: internal error {log.stem}" --body-file "{out}"')
    return 0
