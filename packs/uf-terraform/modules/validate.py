"""Adapt an infrastructure check to the uf task_end protocol."""

import json
import subprocess
import sys

request = json.load(sys.stdin)
command = sys.argv[1:]
if command[0] == "terraform" and request["params"]["runtime"] == "tofu":
    command[0] = "tofu"
try:
    result = subprocess.run(command, cwd=request["project"], capture_output=True, text=True, check=False)
    verdict = "fail" if result.returncode else "pass"
    reason = (result.stdout + result.stderr).strip() if result.returncode else ""
except OSError as exc:
    verdict, reason = "fail", str(exc)
print(json.dumps({"verdict": verdict, "reason": reason}))
