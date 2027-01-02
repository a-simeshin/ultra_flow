"""uf hook entry: decide PreToolUse from the snapshot on a minimal import path; everything else takes the full runner.

Imports here stay light (stdlib, descriptors, the dialect, project resolution, built-in pre_tool checks). The full
runner (config, modules, approval, next) loads only when the snapshot is stale, a module is custom or in warn mode,
the input is malformed, or the event is not PreToolUse.
"""

import json
import os
import sys
from pathlib import Path

from ultra_flow import project as project_
from ultra_flow.hooks import dialects, session, snapshot
from ultra_flow.hooks.event import WRITES, Verdict, say

SLOW = object()


def decide(runtime: str, name: str, stdin: str):
    """The rendered output, None for silence, or SLOW when the full runner must decide."""
    if name != "PreToolUse" or os.environ.get("ULTRA_FLOW") == "off":
        return SLOW
    try:
        dialect = dialects.get(runtime)
        payload = json.loads(stdin or "{}")
    except (KeyError, ValueError):
        return SLOW
    if not isinstance(payload, dict) or any(not isinstance(payload.get(k), t) for k, t in dialect.REQUIRED.get(name, {}).items()):
        return SLOW  # the runner names the format change and fails closed
    event = dialect.parse(name, payload)
    project_.mcp_write(event)
    if event.tool in ("plan_exit", "skill"):
        return SLOW  # plan context and skill routing: the runner owns them
    if event.tool == "shell":
        return _shell(runtime, name, dialect, event)
    if event.tool not in WRITES:
        session.count(event)
        return None  # reads, shell and the rest are not gated here: exit before resolving any project
    target = project_.target(event)
    if target is None:
        return SLOW
    project = project_.find(target.parent)
    if project is None:
        session.count(event)
        return None
    if session.mismatch(project.state, runtime).exists():
        return SLOW
    snap = snapshot.load(project.state)
    if snap is None or not snap["fast"] or project_.is_v1_installed(project):
        return SLOW
    from ultra_flow import state
    from ultra_flow.modules import builtins

    session.count(event)
    req = {"project": str(project.root), "changes": snap["changes"], "paths": [project.rel(target)]}
    for module_id, mode in snap["modules"]:
        verdict = {"reason": "", **builtins.BUILTINS[module_id](req)}
        if mode == "block" and verdict.get("verdict") == "fail":
            from ultra_flow import coexist

            if coexist.exempt(project.root, req["paths"][0]):
                return None  # declared bookkeeping of a detected framework
            state.record_catch(project.state, module_id, "denied_writes")
            return dialects.output(dialect, name, [Verdict("deny", say(verdict, event.agent))], event.agent)
    return None


def _shell(runtime: str, name: str, dialect, event):
    """Profile deny_commands from the snapshot; no project or no patterns is silence."""
    command = event.input.get("command")
    project = project_.find(Path(event.cwd)) if isinstance(command, str) else None
    if project is None:
        session.count(event)
        return None
    snap = snapshot.load(project.state)
    if snap is None or "deny" not in snap:
        return SLOW
    session.count(event)
    if not snap["deny"]:
        return None
    from ultra_flow import deny

    reason = deny.match(command, snap["deny"])
    return dialects.output(dialect, name, [Verdict("deny", reason)], event.agent) if reason else None


def main(runtime: str, name: str) -> int:
    stdin = sys.stdin.read()
    try:
        out = decide(runtime, name, stdin)
    except Exception:  # noqa: BLE001  the full runner fails closed with an error id and a log
        out = SLOW
    if out is SLOW:
        from ultra_flow.hooks import runner

        out = runner.run(runtime, name, stdin)
    if out is not None:
        print(json.dumps(out))
    return 0


def guarded(runtime: str, name: str) -> int:
    """Return a blocking exit before the runtime kills the hook at its own deadline."""
    import threading

    from ultra_flow import runtimes

    def timeout():
        print("uf: write check timed out", file=sys.stderr, flush=True)
        os._exit(2)

    timer = threading.Timer(runtimes.load(runtime)["hook_timeout_seconds"] - 2, timeout)
    timer.start()
    try:
        return main(runtime, name)
    finally:
        timer.cancel()
