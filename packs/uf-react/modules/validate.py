"""Run the framework rule with the project's ESLint plugins."""

import json
import os
import subprocess
import sys
from pathlib import Path

files = [path for path in json.load(sys.stdin)["paths"] if Path(path).is_file()]
npx = "npx.cmd" if os.name == "nt" else "npx"
try:
    if files:
        subprocess.run(
            [npx, "--no", "--", "eslint", "--rule", sys.argv[1], "--", *files],
            capture_output=True, text=True, check=True,
        )
    verdict, reason = "pass", ""
except subprocess.CalledProcessError as exc:
    verdict, reason = "fail", (exc.stdout + exc.stderr).strip() or str(exc)
except OSError as exc:
    verdict, reason = "fail", str(exc)
print(json.dumps({"verdict": verdict, "reason": reason}))
