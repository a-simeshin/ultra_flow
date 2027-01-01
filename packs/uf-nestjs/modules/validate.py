"""Adapt a package-oriented checker to the uf task_end protocol."""

import json
import os
import subprocess
import sys

json.load(sys.stdin)
try:
    result = subprocess.run(
        ["npm.cmd" if os.name == "nt" else "npm", "test"], capture_output=True, text=True, check=False
    )
    verdict = "fail" if result.returncode else "pass"
    reason = (result.stdout + result.stderr).strip() if result.returncode else ""
except OSError as exc:
    verdict, reason = "fail", str(exc)
print(json.dumps({"verdict": verdict, "reason": reason}))
