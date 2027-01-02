"""OpenCode V2 standalone server with a private XDG tree and a local adapter."""

import json
import os
import subprocess
from pathlib import Path


def environment(home: Path, cwd: Path, env: dict, home_env: str) -> dict:
    env = {k: v for k, v in env.items() if not k.startswith("OPENCODE_")}
    env.update(PWD=str(cwd.resolve()), HOME=str(home), XDG_DATA_HOME=str(home / "data"), XDG_STATE_HOME=str(home / "state"))
    env[home_env] = str(home / "config")
    env["XDG_CACHE_HOME"] = str(home / "cache")
    return env


def prepare(tmp: Path, cwd: Path, env: dict, uf: str, home_env: str, shell: bool) -> dict:
    home = tmp / "opencode-home"
    env = environment(home, cwd, env, home_env)
    env["XDG_CACHE_HOME"] = str(tmp / "cache")  # shared with the fixture and seeded update checks
    config = Path(env[home_env]) / "opencode"
    config.mkdir(parents=True)
    settings = {} if shell else {"permissions": [{"action": "shell", "resource": "*", "effect": "deny"}]}
    if env.get("OPENROUTER_API_KEY"):
        settings["model"] = "openrouter/deepseek/deepseek-v4-flash-0731"
    (config / "opencode.json").write_text(json.dumps(settings))
    subprocess.run([uf, "install", "opencode", "--local"], cwd=cwd, env=env, capture_output=True, check=True)
    # A user commits the adapter with the project; folded into the fixture commit it is not a change of the task.
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True, text=True, check=False)
    if top.returncode == 0 and (Path(top.stdout.strip()) / ".opencode").is_dir():
        git = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        subprocess.run([*git, "add", ".opencode"], cwd=top.stdout.strip(), check=True)
        subprocess.run([*git, "commit", "-q", "--amend", "--no-edit"], cwd=top.stdout.strip(), check=True)
    # Record the exact stdin passed by the installed plugin, including events that uf denies.
    spy = home / "uf"
    spy.write_text(f"""#!/usr/bin/env python3
import subprocess, sys
data = sys.stdin.buffer.read() if sys.argv[1] == "hook" else b""
if data:
    with open({str(tmp / "events.jsonl")!r}, "ab") as log:
        log.write(data + b"\\n")
sys.exit(subprocess.run([{uf!r}, *sys.argv[1:]], input=data).returncode)
""")
    spy.chmod(0o700)
    env["PATH"] = str(home) + os.pathsep + env["PATH"]
    return env
