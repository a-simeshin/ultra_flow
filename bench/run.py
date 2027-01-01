"""Repeat a benchmark task. Paths in task.toml are relative to its directory.

Each hidden command counts as one check unless it prints a final JSON line
with hidden_pass and hidden_total. Raw logs are relative to bench/results.
"""

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from datetime import date
from pathlib import Path

import live

sys.path.insert(0, str(live.ROOT / "src"))
import metrics

from ultra_flow import runtimes

BENCH = Path(__file__).resolve().parent
RESULTS = BENCH / "results"
CONFIGS = {p.stem: p for p in (BENCH / "configs").glob("*.toml")}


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


def install_competitor(config, tmp, proj, env, plugins):
    if "plugin" not in config and "install" not in config:
        return
    home = tmp / "home"
    home.mkdir()
    setup = env | {"HOME": str(home), "CLAUDE_CONFIG_DIR": str(home / ".claude"),
                   "XDG_CONFIG_HOME": str(home / ".config")}

    def install(*cmd):
        subprocess.run(cmd, check=True, cwd=proj, env=setup, stdin=subprocess.DEVNULL, stdout=sys.stderr)

    if "plugin" in config:
        plugin = home / "plugin"
        install("git", "init", "-q", str(plugin))
        install("git", "-C", str(plugin), "fetch", "-q", "--depth=1", config["plugin"], config["version"])
        install("git", "-C", str(plugin), "checkout", "-q", "--detach", "FETCH_HEAD")
        plugins.append(plugin)
    if "install" in config:
        # OpenSpec skills call the CLI after initialization.
        env["PATH"] = setup["PATH"] = str(home / "node_modules/.bin") + os.pathsep + env["PATH"]
        for command in config["install"]:
            install(*(arg.format(home=home, version=config["version"]) for arg in command))
        if "skill" in config:
            metadata = (proj / config["skill"]).read_text().split("---", 2)[1]
            if f"version: {config['version']}" not in metadata.splitlines():
                raise ValueError(f"{config['skill']} differs from the benchmark pin")


def runtime_command(args, tmp, proj, env, prompt):
    if args.command:
        return [*shlex.split(args.command), prompt]
    config = args.config
    uf = "uf" in config
    if args.runtime == "claude-code":
        spy = tmp / "spy"
        live.render(live.ROOT / "bench/spy", spy)
        hooks = spy / "hooks/hooks.json"
        start = json.loads(hooks.read_text())["hooks"]["SessionStart"]
        hooks.write_text(json.dumps({"hooks": {"SessionStart": start}}))
        plugins = [spy]
        if uf:
            live.render(live.ADAPTERS / args.runtime, tmp / "uf-plugin")
            plugins.append(tmp / "uf-plugin")
        install_competitor(config, tmp, proj, env, plugins)
        return live.claude_command(proj, prompt, *plugins, local=config.get("local_settings", False))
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
        proj = tmp / "project"
        # Claude keeps the login HOME. Only installers get a temporary HOME.
        env = live.ENV | {"XDG_CACHE_HOME": str(tmp / "cache"), "PYTHONDONTWRITEBYTECODE": "1"}
        checkout(task, spec, proj, env)
        prompt = args.config["prompt"].format(prompt=spec["prompt"])
        cmd = runtime_command(args, tmp, proj, env, prompt)
        source = runtimes.load(args.runtime)["usage"]
        env.update(UF_BENCH="1", UF_SPY_LOG=str(raw / "events.jsonl"), UF_USAGE_LOG=str(raw / f"{source}.jsonl"))
        before = metrics.snapshot(proj)
        previous_children = metrics.child_names(proj / ".ultra_flow") if "uf" in args.config else set()
        start = time.monotonic()
        deadline = start + spec["timeout"]
        prompts = []
        status = 0
        if "auto" in args.config:
            (proj / ".ultra_flow").mkdir(exist_ok=True)
            # The prompt hook only recognizes a standalone command.
            auto = [args.config["auto"] if arg == prompt else arg for arg in cmd]
            prompts.append(args.config["auto"])
            status = execute(auto, proj, env, spec["timeout"], agent)
            cmd.append("--continue")
        if status == 0:
            prompts.append(prompt)
            status = execute(cmd, proj, env, deadline - time.monotonic(), agent)
        elapsed = time.monotonic() - start
        measured = metrics.measure(source, raw, "\n".join(prompts), "claude-sonnet-4-6" if args.runtime == "claude-code" else None)
        edits = metrics.changes(proj, before, None if "uf" in args.config else spec["allowed_paths"], previous_children)
        hidden = spec["hidden_tests"]
        source = task / hidden["path"]
        shutil.copytree(source, proj / source.name)
        result = execute(hidden["command"], proj, env, spec["timeout"], tests)
        passed, total = score(tests, result)
    return {"task": task.name, "config": args.name, "runtime": args.runtime, "repeat": repeat,
            **measured, **edits, "wall_seconds": elapsed,
            "exit": status, "hidden_pass": passed, "hidden_total": total,
            "raw": {"runtime": str(agent.relative_to(RESULTS)), "hidden": str(tests.relative_to(RESULTS))}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, dest="name", choices=sorted(CONFIGS))
    parser.add_argument("--runtime", required=True, choices=live.RUNTIMES)
    parser.add_argument("--task", required=True)
    parser.add_argument("--repeat", type=int, default=5)
    parser.add_argument("--command", help="Replace the runtime executable and flags. The prompt follows as one argument.")
    args = parser.parse_args()
    if args.runtime != "claude-code" and args.name not in ("bare", "uf"):
        parser.error("this configuration requires Claude Code")
    args.config = tomllib.loads(CONFIGS[args.name].read_text())
    tasks = sorted(p.parent for p in (BENCH / "tasks").glob("*/task.toml")
                   if args.task in ("all", p.parent.name))
    if not tasks or args.repeat < 1:
        parser.error("select an existing task and a positive repeat count")
    RESULTS.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="uf-tools-") as tools:
        if "uf" in args.config and not args.command:
            manifest = live.ADAPTERS / "claude-code/.claude-plugin/plugin.json"
            if json.loads(manifest.read_text())["version"] != args.config["uf"]:
                parser.error("uf plugin version differs from the benchmark pin")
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
