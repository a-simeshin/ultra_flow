"""Run check.fast and the owning stacks' task_end modules on the task's actual changes."""

import subprocess
import time
from dataclasses import replace

from ultra_flow import baseline, config, formatting, junit, modules
from ultra_flow.gates.scope import changed
from ultra_flow.modules import protocol
from ultra_flow.project import Project
from ultra_flow.run import run_project_command
from ultra_flow.stacks.detect import catalog_for, native_commands, resolve


def _per_test(p: Project, checks: dict, since_ns: int) -> junit.Result | None:
    """Per-test results of this run when the entry names a JUnit report or a JSON converter, else None."""
    settings = {f"check.{key}": (value, "project") for key, value in checks.items()}
    reports = checks.get("junit")
    if checks.get("result_format", "junit") == "junit" and not reports:
        return None
    try:
        result = junit.parse_check(settings, reports or (), cwd=p.root, since_ns=since_ns)
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        return None
    return result if result.tests else None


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
        checks = native_commands(entry).get("check", {})
        if cmd := checks.get("fast"):
            commands[directory.as_posix()] = cmd, checks
        for mid in dict.fromkeys(stack.get("validators", [])):
            paths.setdefault(mid, []).append(file)
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict) or not entry.get("glob") or "path" in entry:
            continue
        checks = native_commands(entry).get("check", {})
        if (cmd := checks.get("fast")) and formatting._matching(p.root, files, entry["glob"]):
            commands[f"glob-{index}"] = cmd, checks

    tests, failures = [], []
    base = quarantined = None
    for key, (cmd, checks) in commands.items():
        started = time.time_ns()
        result = run_project_command(p, f"check.fast-{key}", cmd)
        if per_test := _per_test(p, checks, started):
            if base is None:
                base = (baseline.cached(p, contract["base_sha"]) if contract.get("base_sha") else None) or {}
                quarantined = baseline.quarantine(p.state)
            tests.extend(per_test.tests)
            if new := baseline.new_failures(per_test, base, quarantined):
                failures.append(f"check.fast {key}: new failures {', '.join(new)} (log {result.log_path})")
            elif result.exit_code and not baseline.failed_ids(per_test):  # crashed before any test failed
                failures.append(f"check.fast {key} failed (exit {result.exit_code}, log {result.log_path})")
            continue
        if result.exit_code:
            failures.append(f"check.fast {key} failed (exit {result.exit_code}, log {result.log_path}); "
                            "no per-test results, so the task answers for the whole command")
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
