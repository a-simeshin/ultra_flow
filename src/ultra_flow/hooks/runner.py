"""uf hook <runtime> <event>: native JSON in, canonical event to gates, native JSON out."""

import json
import sys
from collections.abc import Callable

from ultra_flow.hooks import dialects, gates
from ultra_flow.hooks.event import Event, Verdict

GATES: dict[str, list[Callable[[Event], Verdict | None]]] = {
    "pre_tool": [gates.write_gate],
    "post_tool": [gates.post_tool],
    "session_start": [gates.marker_context],
    "prompt": [gates.approve_by_phrase],
}


def run(runtime: str, name: str, stdin: str) -> dict | None:
    dialect = dialects.get(runtime)
    try:
        event = dialect.parse(name, json.loads(stdin or "{}"))
        verdicts = [v for gate in GATES.get(event.kind, []) if (v := gate(event))]
    except Exception as exc:  # noqa: BLE001  fail closed: a broken gate must not let writes through
        verdicts = [Verdict("deny", f"uf: hook failed ({exc.__class__.__name__}: {exc})")]
    return dialect.render(name, verdicts)


def main(runtime: str, name: str) -> int:
    out = run(runtime, name, sys.stdin.read())
    if out is not None:
        print(json.dumps(out))
    return 0
