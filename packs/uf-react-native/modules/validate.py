"""Run project-local Expo checks without interactive setup."""

import json
import os
import subprocess
import sys
from pathlib import Path

json.load(sys.stdin)
npx = "npx.cmd" if os.name == "nt" else "npx"
try:
    if sys.argv[1] == "expo":
        # Expo bootstraps missing lint configuration even in CI.
        package = json.loads(Path("package.json").read_text(encoding="utf-8"))
        configs = ("eslint.config.js", "eslint.config.cjs", "eslint.config.mjs",
                   "eslint.config.ts", "eslint.config.cts", "eslint.config.mts",
                   ".eslintrc.js", ".eslintrc.cjs", ".eslintrc.yaml", ".eslintrc.yml", ".eslintrc.json")
        configured = package.get("eslintConfig") or any(
            (root / name).is_file() for root in (Path.cwd(), *Path.cwd().parents) for name in configs
        )
        if not configured or not isinstance(package.get("scripts", {}).get("lint"), str):
            raise ValueError("Configure ESLint and a package.json lint script before running expo lint")
    result = subprocess.run(
        [npx, "--no", "--", *sys.argv[1:]], env={**os.environ, "CI": "1"},
        capture_output=True, text=True, check=False,
    )
    verdict = "fail" if result.returncode else "pass"
    reason = (result.stdout + result.stderr).strip() if result.returncode else ""
except (OSError, ValueError) as exc:
    verdict, reason = "fail", str(exc)
print(json.dumps({"verdict": verdict, "reason": reason}))
