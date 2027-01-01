"""Repeat a benchmark task. Paths in task.toml are relative to its directory.

Each hidden command counts as one check unless it prints a final JSON line
with hidden_pass and hidden_total. Raw logs are relative to bench/results.
"""

import argparse
import json
import re
import shlex
import shutil
import subprocess
import tempfile
import time
import tomllib
from datetime import date
from pathlib import Path

import live

BENCH = Path(__file__).resolve().parent
RESULTS = BENCH / "results"


def checkout(task: Path, spec: dict, proj: Path, env: dict) -> None:
    def git(*args, **extra):
        subprocess.run(["git", *args], cwd=proj, env=env | extra, check=True)

    repo = task / spec["repo"]
    sha = spec["sha"]
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError(f"{task.name}: expected a full commit SHA")
    if repo.is_dir() and not (repo / ".git").exists():
        shutil.copytree(repo, proj, ignore=shutil.ignore_patterns("__pycache__"))
        # A plain fixture has no history. Recreate its pinned commit deterministically.
        git("init", "-q", "--object-format=sha1")
        git("-c", "core.autocrlf=input", "add", "-f", ".")
        stamp = "2000-01-01T00:00:00Z"
        git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "fixture",
            GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp)
    else:
        source = str(repo) if repo.is_dir() else spec["repo"]
        subprocess.run(["git", "clone", "-q", "--no-checkout", source, str(proj)], check=True)
    git("checkout", "-q", "--detach", sha)


def runtime_command(args, tmp, proj, env, prompt):
    if args.command:
        return [*shlex.split(args.command), prompt]
    uf = args.config == "uf"
    if args.runtime == "claude-code":
        plugins = []
        if uf:
            live.render(live.ADAPTERS / args.runtime, tmp / "uf-plugin")
            plugins.append(tmp / "uf-plugin")
        return live.claude_command(proj, prompt, *plugins)
    settings = json.loads((live.ADAPTERS / args.runtime / "settings.json").read_text()) if uf else {"hooks": {}}
    env["GIGACODE_HOME"] = str(live.gigacode_home(tmp, settings))
    return live.gigacode_command(proj, prompt)


def execute(cmd, proj, env, timeout, log):
    with log.open("ab") as output:
        try:
            return subprocess.run(cmd, check=False, shell=isinstance(cmd, str), cwd=proj, env=env, timeout=timeout,
                                  stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT).returncode
        except subprocess.TimeoutExpired as exc:
            output.write(f"\n{exc}\n".encode())
            return 124
        except OSError as exc:
            output.write(f"{exc}\n".encode())
            return 127


def score(log, status):
    lines = log.read_text(errors="replace").splitlines()
    if lines:
        try:
            counts = json.loads(lines[-1])
        except ValueError:
            counts = None
        if isinstance(counts, dict) and {"hidden_pass", "hidden_total"} <= counts.keys():
            return counts["hidden_pass"], counts["hidden_total"]
    return int(status == 0), 1


def run(args, task, spec, repeat):
    raw = Path(tempfile.mkdtemp(dir=RESULTS, prefix=f"{task.name}-"))
    agent, tests = raw / "runtime.txt", raw / "hidden.txt"
    with tempfile.TemporaryDirectory(prefix="uf-bench-") as directory:
        tmp = Path(directory)
        proj, home = tmp / "project", tmp / "home"
        home.mkdir()
        env = live.ENV | {"HOME": str(home), "USERPROFILE": str(home), "XDG_CACHE_HOME": str(tmp / "cache"),
                          "CLAUDE_CONFIG_DIR": str(home / ".claude"), "PYTHONDONTWRITEBYTECODE": "1"}
        checkout(task, spec, proj, env)
        cmd = runtime_command(args, tmp, proj, env, spec["prompt"])
        deadline = time.monotonic() + spec["timeout"]
        status = 0
        if args.config == "uf":
            (proj / ".ultra_flow").mkdir(exist_ok=True)
            # The prompt hook only recognizes a standalone command.
            auto = ["/ultra_flow:auto" if arg == spec["prompt"] else arg for arg in cmd]
            status = execute(auto, proj, env, spec["timeout"], agent)
            cmd.append("--continue")
        if status == 0:
            status = execute(cmd, proj, env, deadline - time.monotonic(), agent)
        hidden = spec["hidden_tests"]
        source = task / hidden["path"]
        shutil.copytree(source, proj / source.name)
        result = execute(hidden["command"], proj, env, spec["timeout"], tests)
        passed, total = score(tests, result)
    return {"task": task.name, "config": args.config, "runtime": args.runtime, "repeat": repeat,
            "exit": status, "hidden_pass": passed, "hidden_total": total,
            "raw": {"runtime": str(agent.relative_to(RESULTS)), "hidden": str(tests.relative_to(RESULTS))}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, choices=["bare", "uf"])
    parser.add_argument("--runtime", required=True, choices=live.RUNTIMES)
    parser.add_argument("--task", required=True)
    parser.add_argument("--repeat", type=int, default=5)
    parser.add_argument("--command", help="Replace the runtime executable and flags. The prompt follows as one argument.")
    args = parser.parse_args()
    tasks = sorted(p.parent for p in (BENCH / "tasks").glob("*/task.toml")
                   if args.task in ("all", p.parent.name))
    if not tasks or args.repeat < 1:
        parser.error("select an existing task and a positive repeat count")
    RESULTS.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="uf-tools-") as tools:
        if args.config == "uf" and not args.command:
            live.install(Path(tools))
        for task in tasks:
            spec = tomllib.loads((task / "task.toml").read_text())
            for repeat in range(1, args.repeat + 1):
                line = json.dumps(run(args, task, spec, repeat))
                with (RESULTS / f"runs-{date.today()}.jsonl").open("a", encoding="utf-8") as out:
                    print(line, file=out)
                print(line, flush=True)


if __name__ == "__main__":
    main()
