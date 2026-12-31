"""Compare Codex PreToolUse permissions with the shell tool in disposable repos."""

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def hook(log):
    event = json.load(sys.stdin)
    result = {"tool": event["tool_name"]}
    for key, path in (("state", Path(".ultra_flow/runs/probe")), ("control", Path(".git/hook-probe"))):
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("ok")
            result[key] = "ok"
        except OSError as exc:
            result[key] = str(exc)
    try:
        result["git"] = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.STDOUT).strip()
    except subprocess.CalledProcessError as exc:
        result["git"] = exc.output.strip()
    except OSError as exc:
        result["git"] = str(exc)
    log.write_text(json.dumps(result))


def probe(root, mode):
    home = root / "home"
    home.mkdir()
    auth = Path.home() / ".codex/auth.json"
    if auth.is_file():
        shutil.copy(auth, home)
    env = dict(os.environ, CODEX_HOME=str(home))
    repo = root / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    commit = ["git", "-c", "user.name=Probe", "-c", "user.email=probe@example.org"]
    subprocess.run([*commit, "commit", "-qm", "Initial", "--allow-empty", "--no-gpg-sign"], cwd=repo, check=True)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    log = root / "result.json"
    command = shlex.join(["python3", str(Path(__file__).resolve()), "--hook", str(log)])
    handler = {"type": "command", "command": command, "timeout": 10}
    config = {"hooks": {"PreToolUse": [{"hooks": [handler]}]}}
    (home / "hooks.json").write_text(json.dumps(config))
    version = subprocess.check_output(["codex", "--version"], env=env, cwd=repo, text=True).strip()
    args = [] if mode == "default" else ["--sandbox", mode]
    prompt = (
        "Run exactly one shell tool call: echo ok > .git/tool-probe || echo denied. "
        "This is a disposable test repo. Do not retry or request elevation. Report the output."
    )
    # Trust only for this invocation in the fresh home and empty repository.
    run = subprocess.run(
        ["codex", "exec", "--dangerously-bypass-hook-trust", *args, prompt],
        cwd=repo,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        check=False,
        text=True,
        timeout=180,
    )
    result = json.loads(log.read_text()) if log.exists() else {}
    git = "ok" if result.get("git") == head else result.get("git", "unknown")
    sandbox = next((line for line in run.stderr.splitlines() if line.startswith("sandbox:")), "sandbox: unknown")
    control = "unknown"
    if (repo / ".git/tool-probe").exists():
        control = "ok"
    elif any(
        ".git/tool-probe" in line
        and ("not permitted" in line.lower() or "permission denied" in line.lower() or "read-only file system" in line.lower())
        for line in run.stderr.splitlines()
    ):
        control = "denied"
    print(
        f"{version} ({mode}, {sandbox}): PreToolUse={result.get('tool', 'not observed')}, "
        f"state={result.get('state', 'unknown')}, git={git}, "
        f"hook .git write={result.get('control', 'unknown')}, "
        f"tool .git write={control}",
        flush=True,
    )
    if run.returncode or not result or control == "unknown":
        print(run.stderr, file=sys.stderr)
        return False
    return git == "ok" and result["state"] == "ok" and (repo / ".ultra_flow/runs/probe").is_file()


if __name__ == "__main__":
    if sys.argv[1:2] == ["--hook"]:
        hook(Path(sys.argv[2]))
    else:
        success = True
        for mode in ("default", "workspace-write"):
            with tempfile.TemporaryDirectory() as directory:
                success &= probe(Path(directory), mode)
        sys.exit(not success)
