"""Run project-local tools and return a task_end verdict."""

import json
import os
import subprocess
import sys
from pathlib import Path

paths = json.load(sys.stdin)["paths"]
args = sys.argv[1:]
if args[0] in ("eslint", "prettier"):
    files = [path for path in paths if Path(path).is_file()]
    if not files:
        print(json.dumps({"verdict": "pass", "reason": ""}))
        sys.exit()
    args.extend(["--", *files])
try:
    npx = "npx.cmd" if os.name == "nt" else "npx"
    result = subprocess.run([npx, "--no", "--", *args], capture_output=True, text=True, check=False)
    verdict = "fail" if result.returncode else "pass"
    reason = (result.stdout + result.stderr).strip() if result.returncode else ""
except OSError as exc:
    verdict, reason = "fail", str(exc)
print(json.dumps({"verdict": verdict, "reason": reason}))
