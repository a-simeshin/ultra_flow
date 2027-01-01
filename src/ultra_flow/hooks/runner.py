"""uf hook <runtime> <event>: native JSON in, canonical event to gates, native JSON out."""

import json
import os
import sys
from collections.abc import Callable

from ultra_flow import health
from ultra_flow import project as project_
from ultra_flow.hooks import dialects, gates, session
from ultra_flow.hooks.event import Event, Verdict


def _update(event: Event) -> Verdict | None:
    from ultra_flow import update

    return update.hook(event)


GATES: dict[str, list[Callable[[Event], Verdict | None]]] = {
    "pre_tool": [gates.write_gate, gates.plan_exit, gates.route, gates.shell_gate],
    "post_tool": [gates.post_tool],
    "session_start": [health.session_start, gates.bootstrap, _update],  # health first: the bootstrap reports what it found
    "prompt": [gates.switched, gates.turn_start, gates.bootstrap, gates.auto_mode, gates.approve_by_phrase, _update],  # turn start first: an approval by phrase moves the state
    "prompt_expansion": [gates.route, gates.auto_mode, gates.approve_by_phrase],
    "cwd_changed": [gates.cwd_changed],
    "stop": [gates.stop_gate],
}


def run(runtime: str, name: str, stdin: str) -> dict | None:
    from ultra_flow import failures

    dialect = dialects.get(runtime)
    event, payload = None, {}
    try:
        payload = json.loads(stdin or "{}")
        if problems := health.format_problems(dialect.REQUIRED.get(name, {}), payload):
            if os.environ.get("ULTRA_FLOW") == "off":
                return None
            return dialects.output(dialect, name, failures.format_changed(runtime, name, payload, problems), None)
        event = dialect.parse(name, payload)
        project_.mcp_write(event)
        session.count(event)
        if os.environ.get("ULTRA_FLOW") == "off":
            failures.ungated(event)
            return None
        targets = dialect.expand(event) if hasattr(dialect, "expand") else [event]
        verdicts = []
        for target in targets:
            shim = failures.version_shim(target)
            if shim:
                verdicts.append(shim)
                if shim.decision == "deny":
                    continue
            verdicts.extend(v for gate in GATES.get(target.kind, []) if (v := gate(target)))
    except Exception as exc:  # noqa: BLE001  fail closed on writes: a broken gate must not let them through
        verdicts = failures.handle(exc, runtime, name, event, payload if isinstance(payload, dict) else {})
    return dialects.output(dialect, name, verdicts, event.agent if event else None)


def main(runtime: str, name: str) -> int:
    out = run(runtime, name, sys.stdin.read())
    if out is not None:
        print(json.dumps(out))
    return 0
