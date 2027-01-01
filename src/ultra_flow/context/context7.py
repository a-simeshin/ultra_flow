import json
import math
import os
import re
import subprocess
import tomllib
from pathlib import Path

from ultra_flow import config, project
from ultra_flow.context.external import argv
from ultra_flow.modules.protocol import DEFAULT_TIMEOUT, CallError
from ultra_flow.stacks.detect import catalog_for, resolve
from ultra_flow.update_sources import offline

VERSION = r"[0-9]+(?:(?:a|b|rc)\d+)?(?:[.+_-][0-9A-Za-z]+)*"


def versions(name: str, root: Path, state: Path):
    def read(file):
        path = root / file
        if path.is_file() and not path.is_symlink():
            return path.read_text(encoding="utf-8")
        return ""

    if lock := read("uv.lock"):
        for package in tomllib.loads(lock).get("package", []):
            if re.sub(r"[-_.]+", "-", package["name"].lower()) == re.sub(r"[-_.]+", "-", name.lower()):
                yield package.get("version")
    if lock := read("package-lock.json"):
        data = json.loads(lock)
        package = data.get("packages", {}).get(f"node_modules/{name}") or data.get("dependencies", {}).get(name)
        if package:
            yield package.get("version")
    package = re.escape(name)
    if lock := read("pnpm-lock.yaml"):
        for line in lock.splitlines():
            if match := re.fullmatch(rf"""  ['"]?/?{package}[@/]({VERSION})(?:\(.*\))?['"]?:\s*""", line):
                yield match[1]
    if lock := read("yarn.lock"):
        version_line = rf"""(?m)^  version:? ['"]?({VERSION})['"]?\s*$"""
        for entry in re.split(r"(?m)^(?=\S)", lock):
            if re.match(rf"""['"]?{package}@""", entry) and (match := re.search(version_line, entry)):
                yield match[1]
    _, _, stack, _ = resolve(project.Project(root, state), catalog_for(state), "uf.lock")
    for pattern in stack.get("paths", {}).get("lockfile_patterns", []):
        file, _, template = pattern.partition(":")
        if not file or Path(file).name != file or "{name}" not in template or template.count("{version}") != 1:
            raise CallError("invalid stack lockfile pattern")
        before, after = (part.replace("{name}", name) for part in template.split("{version}"))
        for line in read(file).splitlines():
            if match := re.fullmatch(re.escape(before) + f"({VERSION})" + re.escape(after), line):
                yield match[1]


def provide(req: dict) -> dict:
    params = req.get("params", {})
    operation = req.get("operation", "search")
    name = params.get("package")
    if operation == "search" and (not name or name not in req.get("tags", [])):
        return {"items": []}
    library = params.get("id")
    if operation == "fetch" and req.get("path") != library:
        return {"item": None}
    state = Path(req["state"]) if req.get("state") else None
    if offline() or "CI" in os.environ or config.load(state).get("network.context7", (False,))[0] is not True:
        raise CallError("Context7 off")
    if not state or not isinstance(name, str) or not name:
        raise CallError("expected a project and package")
    try:
        root = Path(req.get("project") or state.parent).resolve()
        locked = {v for v in versions(name, root, state) if isinstance(v, str) and re.fullmatch(VERSION, v)}
        if len(locked) != 1:
            raise CallError("missing or ambiguous locked version")
        version = locked.pop()
        if operation == "version":
            return {"version": version}
        question = params["question"]
        if not isinstance(library, str) or not re.fullmatch(r"/[\w.-]+/[\w.-]+", library):
            raise CallError("expected a Context7 library id")
        if not isinstance(question, str) or not question.strip() or question.lstrip().startswith("-"):
            raise CallError("expected a public API question")
        timeout = params.get("timeout", DEFAULT_TIMEOUT)
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout <= 0:
            raise CallError("expected a positive timeout")
        command = argv(params.get("command", ["ctx7"]))
        result = subprocess.run(
            [*command, "docs", library, question, "--tag", version], stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", timeout=timeout, check=True,
        )
        if not result.stdout.strip():
            raise CallError("empty Context7 response")
    except subprocess.TimeoutExpired:
        raise CallError("Context7 timed out") from None
    except (OSError, subprocess.CalledProcessError, KeyError, AttributeError, TypeError, ValueError, OverflowError, RecursionError):
        raise CallError("invalid Context7 configuration, lockfile or command failure") from None
    item = {"source": "context7", "kind": "api", "path": library, "version": version,
            "topic": name, "tags": [name], "body": result.stdout}
    return {"item": item} if operation == "fetch" else {"items": [item]}
