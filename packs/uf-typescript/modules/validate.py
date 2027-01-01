"""Run project tools through npx and return the uf task_end verdict."""

import json
import os
import subprocess
import sys
from pathlib import Path

npx = "npx.cmd" if os.name == "nt" else "npx"


def run(*args):
    return subprocess.run([npx, "--no", "--", *args], capture_output=True, text=True, check=True)


def validate(tool, paths):
    if tool == "tsc":
        run("tsc", "--noEmit")
        return
    files = [name for name in paths if Path(name).is_file()]
    if not files:
        return
    if tool == "prettier":
        run("prettier", "--check", "--", *files)
        return
    version = run("tsc", "--version").stdout
    major = int(version.removeprefix("Version ").split(".")[0])
    if major >= 7:
        run("biome", "lint", "--error-on-warnings", "--", *files)
    else:
        run("eslint", "--", *files)


try:
    validate(sys.argv[1], json.load(sys.stdin)["paths"])
    verdict, reason = "pass", ""
except subprocess.CalledProcessError as exc:
    verdict, reason = "fail", (exc.stdout + exc.stderr).strip() or str(exc)
except (OSError, ValueError) as exc:
    verdict, reason = "fail", str(exc)
print(json.dumps({"verdict": verdict, "reason": reason}))
