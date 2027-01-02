"""Hermes native plugin. Only import uf inside the guarded callback."""

import json
import os
import sys
from contextvars import copy_context
from pathlib import Path
from threading import Thread

ROOT = Path(__file__).parent
HOOKS = json.loads((ROOT / "hooks.json").read_text(encoding="utf-8"))


def dispatch(name, payload):
    from ultra_flow.hooks.runner import run

    return run("hermes", name, json.dumps(payload))


def callback(name, settings):
    def invoke(**kwargs):
        if settings["tools"] and kwargs.get("tool_name") not in settings["tools"]:
            return None
        closed = settings["fail_closed"]
        if isinstance(closed, list):
            closed = kwargs.get("tool_name") in closed
        failure = {"action": "block", "message": "uf: hook failed or timed out"} if closed else None
        result = [failure]

        def decide():
            try:
                payload = {k: kwargs[k] for k in ("tool_name", "args", "session_id", "turn_id", "user_message", "parent_session_id") if k in kwargs}
                from agent.runtime_cwd import scoped_session_cwd
                from tools.terminal_tool import tool_session_cwd

                cwd = tool_session_cwd(kwargs.get("task_id")) or scoped_session_cwd() or os.getcwd()
                payload.update(hook_event_name=name, cwd=cwd)
                result[0] = dispatch(name, payload)
            except Exception:  # noqa: BLE001  Fail closed even when the runtime swallows exceptions.
                return  # Keep the failure verdict even if uf cannot be imported.

        try:
            worker = Thread(target=copy_context().run, args=(decide,), daemon=True)
            worker.start()
            worker.join(settings["timeout"])
            return failure if worker.is_alive() else result[0]
        except Exception:  # noqa: BLE001  Fail closed even when the runtime swallows exceptions.
            return failure

    return invoke


def register(ctx):
    core = ROOT / "core-path"
    if core.exists():
        sys.path.append(core.read_text(encoding="utf-8").strip())
    for name, settings in HOOKS.items():
        ctx.register_hook(name, callback(name, settings))
    for skill in ROOT.glob("skills/*/SKILL.md"):
        ctx.register_skill(skill.parent.name, skill)
