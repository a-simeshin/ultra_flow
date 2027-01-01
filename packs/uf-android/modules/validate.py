"""Adapt a Kotlin project check to the uf task_end protocol."""

import json
import subprocess
import sys
from pathlib import Path

request = json.load(sys.stdin)
root = Path(request["project"])
command = sys.argv[1:]
if command[0] == "gradle":
    wrapper = root / ("gradlew.bat" if sys.platform == "win32" else "gradlew")
    if wrapper.is_file():
        command[0] = str(wrapper.resolve())
    if sys.platform == "win32":  # lintDebug on the failing fixture hung past 600 s on the Windows runner with a daemon
        command.append("--no-daemon")
try:
    result = subprocess.run(command, cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False)
    verdict = "fail" if result.returncode else "pass"
    reason = (result.stdout + result.stderr).strip() if result.returncode else ""
except OSError as exc:
    verdict, reason = "fail", str(exc)
print(json.dumps({"verdict": verdict, "reason": reason}))
