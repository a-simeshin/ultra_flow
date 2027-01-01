"""uf doctor enforcement: pipe a synthetic out-of-scope write through each installed PreToolUse hook and expect a deny."""

import json
import os
import shlex
import shutil
import subprocess
from pathlib import Path

from ultra_flow import runtimes
from ultra_flow.doctor import TOOLS
from ultra_flow.project import STATE

PROBES = (f"{STATE}/runs/doctor-probe/outside.txt", f"{STATE}/principles.toml")


def _hook_files(runtime: dict, root: Path) -> list[Path]:
    home = os.environ.get(runtime["config_env"]) or runtime["config_dir"]
    files = [root / runtime["local_dir"] / "settings.json", Path(home).expanduser() / "settings.json"]
    plugins = Path(home).expanduser() / "plugins"
    # ponytail: scans every installed plugin; read the plugin registry if this gets slow
    return files + (sorted(plugins.glob("**/hooks/hooks.json")) if plugins.is_dir() else [])


def installed_command(runtime: dict, root: Path) -> str | None:
    """The PreToolUse command the runtime runs for uf, from its installed hooks file."""
    needle = f"hook {runtime['id']} PreToolUse"
    for path in _hook_files(runtime, root):
        try:
            groups = json.loads(path.read_text(encoding="utf-8")).get("hooks", {}).get("PreToolUse", [])
        except (OSError, ValueError, AttributeError):
            continue
        for group in groups:
            for hook in group.get("hooks", []):
                if needle in hook.get("command", ""):
                    return hook["command"]
    return None


def denied(command: str, runtime: str, root: Path, target: str) -> bool:
    event = {"cwd": str(root), "session_id": "doctor", "hook_event_name": "PreToolUse",
             "tool_name": TOOLS[runtime][0], "tool_input": {"file_path": str(root / target), "content": "probe"}}
    argv = shlex.split(command)
    argv[0] = shutil.which(argv[0]) or argv[0]
    r = subprocess.run(argv, input=json.dumps(event), capture_output=True, text=True, cwd=root, check=False, timeout=60)
    if r.returncode == 2:
        return True
    try:
        return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
    except (ValueError, KeyError, TypeError):
        return False


def check(root: Path, t=str) -> dict:
    """One setup row: ok when every installed runtime denies both probes."""
    checked, failing = [], []
    for rid in TOOLS:
        runtime = runtimes.load(rid)
        command = installed_command(runtime, root)
        if command is None:
            continue
        checked.append(rid)
        if not all(denied(command, rid, root, target) for target in PROBES):
            failing.append(rid)
    if failing:
        return {"id": "enforcement", "status": "fail",
                "detail": "; ".join(t("gates are not enforcing on {runtime}").format(runtime=r) for r in failing),
                "fix": t("uf install {runtime}, then restart the session").format(runtime=failing[0])}
    if not checked:
        return {"id": "enforcement", "status": "warn", "detail": t("no runtime has uf hooks installed"), "fix": t("uf install <runtime>")}
    return {"id": "enforcement", "status": "ok", "detail": t("out-of-scope writes denied on {runtimes}").format(runtimes=", ".join(checked)), "fix": ""}
