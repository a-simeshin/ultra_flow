"""Run native checks and return the uf task_end verdict."""

import json
import subprocess
import sys
from pathlib import Path


def run(*args):
    subprocess.run(args, capture_output=True, text=True, check=True)


def validate(tool, paths):
    files = [str(Path(path).absolute()) for path in paths if Path(path).is_file()]
    if tool == "clang-format":
        if files:
            run(tool, "--dry-run", "--Werror", *files)
    elif tool == "clang-tidy":
        if files:
            run(tool, "-p", "build", "--checks=clang-analyzer-core.*", "--warnings-as-errors=*", *files)
    elif tool == "cppcheck":
        run(tool, "--project=build/compile_commands.json", "--error-exitcode=1")
    elif tool == "sanitizers":
        flags = "-fsanitize=address,undefined -fno-sanitize-recover=all"
        run("cmake", "-S", ".", "-B", "build-sanitized", f"-DCMAKE_CXX_FLAGS={flags}")
        run("cmake", "--build", "build-sanitized", "--config", "Debug")
        run("ctest", "--test-dir", "build-sanitized", "-C", "Debug", "--no-tests=error", "--output-on-failure")
    else:
        raise ValueError(f"Unknown validator: {tool}")


try:
    validate(sys.argv[1], json.load(sys.stdin)["paths"])
    verdict, reason = "pass", ""
except subprocess.CalledProcessError as exc:
    verdict, reason = "fail", (exc.stdout + exc.stderr).strip() or str(exc)
except (OSError, ValueError) as exc:
    verdict, reason = "fail", str(exc)
print(json.dumps({"verdict": verdict, "reason": reason}))
