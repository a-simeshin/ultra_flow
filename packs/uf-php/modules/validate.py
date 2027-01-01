"""Adapt a file-oriented checker to the uf task_end protocol."""

import json
import subprocess
import sys
from pathlib import Path

request = json.load(sys.stdin)
paths = [name for name in request["paths"] if Path(name).is_file()]
if not paths:
    print(json.dumps({"verdict": "pass", "reason": "No remaining files to check"}))
    sys.exit()

try:
    result = subprocess.run(
        [*sys.argv[1:], "--", *paths], capture_output=True, text=True, check=False
    )
    verdict = "fail" if result.returncode else "pass"
    reason = (result.stdout + result.stderr).strip() if result.returncode else ""
except OSError as exc:
    verdict, reason = "fail", str(exc)
print(json.dumps({"verdict": verdict, "reason": reason}))
