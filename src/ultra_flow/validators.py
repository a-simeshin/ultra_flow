"""Run check.fast and the owning stacks' task_end modules on the task's actual changes."""

import time
from dataclasses import replace

from ultra_flow import config, formatting, junit, modules
from ultra_flow.gates.scope import changed
from ultra_flow.modules import protocol
from ultra_flow.principles.doctor import TIMEOUT
from ultra_flow.project import Project
from ultra_flow.run import run_project_command
from ultra_flow.stacks.detect import catalog_for, native_commands, resolve


def check_fast(p: Project, change: str, contract: dict, task: dict) -> tuple[junit.Result, list[str]]:
    catalog = catalog_for(p.state)
    entries = config._read(p.state / "config.toml").get("paths", [])
    if not catalog and not entries:
        return junit._result([]), []
    owned = set(task["files"]) | set(task.get("tests") or [])
    files = sorted(owned.intersection(changed(p, change, contract.get("base_sha"))))
    commands, paths = {}, {}
    for file in files:
        directory, _, stack, entry = resolve(p, catalog, file)
        if cmd := native_commands(entry).get("check", {}).get("fast"):
            commands[directory.as_posix()] = cmd
        for mid in dict.fromkeys(stack.get("validators", [])):
            paths.setdefault(mid, []).append(file)
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict) or not entry.get("glob") or "path" in entry:
            continue
        cmd = native_commands(entry).get("check", {}).get("fast")
        if cmd and formatting._matching(p.root, files, entry["glob"]):
            commands[f"glob-{index}"] = cmd

    tests, failures = [], []
    for key, cmd in commands.items():
        result = run_project_command(p, f"check.fast-{key}", cmd, TIMEOUT)
        if result.exit_code:
            failures.append(f"check.fast {key} failed (exit {result.exit_code}, log {result.log_path})")
        tests.append(junit.Test(f"check.fast::{key}", key, "check.fast", None, result.duration,
                                "failed" if result.exit_code else "passed"))

    if not paths:
        return junit._result(tests), failures
    known, cfg = modules.discover(p.state), config.load(p.state)
    report = modules.report_path(p.state, change)
    event = {"kind": "task_end", "task": task["id"]}
    for mid, candidates in paths.items():
        if mid not in known or "task_end" not in known[mid].events:
            raise config.ConfigError(f"check.fast: expected a task_end validator module named {mid}")
        module = known[mid]
        mode = config.mode(cfg, mid)
        if mode == "off":
            continue
        selected = sorted({f for pattern in module.scope for f in formatting._matching(p.root, candidates, pattern)})
        if not selected:
            continue
        prefix = f"modules.{mid}.params."
        module = replace(module, params={k.removeprefix(prefix): v for k, (v, _) in cfg.items() if k.startswith(prefix)})
        request = protocol.request(module, event, p.root, change, contract, mode, selected)
        start = time.perf_counter()
        verdict = protocol.run(module, request, p.root, report)
        elapsed = time.perf_counter() - start
        if modules.evaluate(module, mode, lambda verdict=verdict: verdict, report):
            failures.append(f"{mid}: {verdict['reason'] or 'validator failed'}")
        tests.append(junit.Test(f"validators::{mid}", mid, "validators", None, elapsed,
                                "failed" if verdict["verdict"] == "fail" else "passed"))
    return junit._result(tests), failures
