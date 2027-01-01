"""Prove a single hidden contract fails at the pin and passes after git apply."""

import argparse
import os
import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

import run


def main():
    tasks = run.BENCH / "tasks"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=sorted(p.parent.name for p in tasks.glob("*/task.toml")))
    task = tasks / parser.parse_args().task
    spec = tomllib.loads((task / "task.toml").read_text())
    hidden = spec["hidden_tests"]
    env = os.environ | {"PYTHONDONTWRITEBYTECODE": "1"}
    with tempfile.TemporaryDirectory(prefix="uf-check-") as directory:
        tmp = Path(directory)
        project = tmp / "project"
        run.checkout(task, spec, project, env)
        source = task / hidden["path"]
        shutil.copytree(source, project / source.name)
        for phase in ("red", "green"):
            if phase == "green":
                subprocess.run(["git", "apply", task / "reference.patch"], cwd=project, check=True)
            log = tmp / phase
            status = run.execute(hidden["command"], project, env, spec["timeout"], log)
            output = log.read_text(errors="replace").strip()
            if phase == "red":
                valid = status == 1 and "AssertionError" in output
            else:
                valid = status == 0 and output.endswith("OK") and (
                    output == "OK" or "Ran 1 test in " in output
                )
            if not valid:
                raise SystemExit(f"{task.name}: expected {phase}, got exit {status}\n{output}")
            print(f"{task.name} {spec['sha']} {phase}", flush=True)


if __name__ == "__main__":
    main()
