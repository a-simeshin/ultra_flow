"""Coexistence descriptors: other frameworks described as data (see docs/coexist/README.md)."""

import argparse
import datetime
import json
import os
import re
import subprocess
import tomllib
from fnmatch import fnmatchcase
from importlib.resources import files
from pathlib import Path

from ultra_flow import health, runtimes

STRS = [str]
# A dict is a table (key "*" allows any key), a one-item list is an array of that item, a type is a leaf.
SCHEMA = {
    "schema_version": int, "id": str, "name": str, "version_range": str,
    "detect": {"plugin_ids": STRS, "dirs": STRS, "files": STRS,
               "version_from": {"file": str, "regex": str, "command": STRS}},
    "lifecycle": [{"skill": str, "route_to": str, "reason": str, "applies_to": str}],
    "crosswalk": {"*": str},
    "bookkeeping_paths": STRS,
    "marker_block": [{"file": str, "begin": str, "end": str}],
    "write_mcp_tools": [{"name": str, "path_key": str}], "git_guards": STRS, "question_skills": STRS, "name_collisions": STRS,
    "source": {"docs_urls": STRS, "checked_on": (str, datetime.date), "checked_version": str},
    "integration": {k: STRS for k in ("takes_over", "stays", "shared_artifacts", "user_commands", "configure_uf", "configure_theirs")},
    "interview": [{"id": str, "question": str}],
    "readiness": [{"id": str, "why": str, "command": str, "check": str, "needs_admin": bool, "optional": bool}],
}
REQUIRED = {"": ("schema_version", "id", "name", "version_range", "detect"), "lifecycle": ("skill", "route_to", "reason"),
            "marker_block": ("file", "begin", "end"), "write_mcp_tools": ("name", "path_key"), "interview": ("id", "question"),
            "readiness": ("id", "why", "command", "check")}
TIMEOUT = 1.5  # seconds: a version_from command must not slow doctor down
RANGE = re.compile(r"\s*(==|!=|<=|>=|~=|<|>)\s*\d+(\.\d+)*\s*$")


def _name(spec) -> str:
    return {str: "string", int: "integer", bool: "boolean"}.get(spec, "string or date")


def _check(value, spec, at: str) -> list[str]:
    if isinstance(spec, dict):
        if not isinstance(value, dict):
            return [f"{at}: expected a table"]
        problems = [f"{at + '.' if at else ''}{k}: required" for k in REQUIRED.get(re.sub(r"\[\d+\]$", "", at), ()) if k not in value]
        for key, item in value.items():
            sub = spec.get(key, spec.get("*"))
            where = f"{at}.{key}" if at else key
            problems += [f"{where}: unknown key"] if sub is None else _check(item, sub, where)
        return problems
    if isinstance(spec, list):
        if not isinstance(value, list):
            return [f"{at}: expected an array"]
        return [p for i, item in enumerate(value) for p in _check(item, spec[0], f"{at}[{i}]")]
    if isinstance(value, bool) and spec is not bool or not isinstance(value, spec):
        return [f"{at}: expected {_name(spec)}"]
    return []


def check(data: dict) -> list[str]:
    """Problems of one descriptor, each naming its key path; unknown keys are errors."""
    problems = _check(data, SCHEMA, "")
    if problems:
        return problems
    if data["schema_version"] != 1:
        problems.append("schema_version: only 1 is supported")
    if not all(RANGE.match(p) for p in data["version_range"].split(",")):
        problems.append("version_range: expected a PEP 440 specifier such as >=1.0,<2")
    problems += [f"lifecycle[{i}].applies_to: only uf_changes" for i, r in enumerate(data.get("lifecycle", []))
                 if r.get("applies_to", "uf_changes") != "uf_changes"]
    problems += [f"bookkeeping_paths: {g} is a product or uf path, never foreign bookkeeping"
                 for g in data.get("bookkeeping_paths", []) if _reserved(g.lstrip("!"))]
    source = data["detect"].get("version_from")
    if source is not None:
        if ("command" in source) == ("file" in source) or ("file" in source) != ("regex" in source):
            problems.append("detect.version_from: either file and regex, or command")
        try:
            re.compile(source.get("regex", ""))
        except re.error as exc:
            problems.append(f"detect.version_from.regex: {exc}")
    return problems


def shipped() -> Path:
    return Path(str(files("ultra_flow") / "coexist"))


def _paths(targets: list[Path]) -> list[Path]:
    return [f for t in targets for f in (sorted(t.glob("*.toml")) if t.is_dir() else [t])]


def validate(targets: list[Path]) -> tuple[dict[str, dict], list[str]]:
    """Descriptors by id (later files win) and problems as `file: key: problem`."""
    found, problems = {}, []
    for path in _paths(targets):
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
            problems.append(f"{path}: {exc}")
            continue
        errors = check(data)
        problems += [f"{path}: {e}" for e in errors]
        if not errors:
            found[data["id"]] = data
    return found, problems


def load(root: Path) -> tuple[dict[str, dict], list[str]]:
    """Shipped descriptors, then the project's `.ultra_flow/coexist/`: a project file with the same id wins."""
    return validate([d for d in (shipped(), root / ".ultra_flow" / "coexist") if d.is_dir()])


def _plugins() -> dict[str, str]:
    """Installed Claude Code plugins: `name@marketplace` and bare `name` to version."""
    d = runtimes.load("claude-code")
    home = Path(os.environ.get(d["config_env"]) or Path(d["config_dir"]).expanduser())
    try:
        data = json.loads((home / "plugins" / "installed_plugins.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out = {}
    for key, entries in (data.get("plugins") or {}).items():
        version = next((e.get("version") for e in entries if isinstance(e, dict)), None) if isinstance(entries, list) else None
        out[key] = out[key.split("@")[0]] = str(version or "")
    return out


def _version(root: Path, source: dict | None) -> str | None:
    if not source:
        return None
    if "command" in source:
        try:
            text = subprocess.run(source["command"], cwd=root, capture_output=True, text=True, timeout=TIMEOUT, check=False).stdout
        except (OSError, subprocess.TimeoutExpired):
            return None
        pattern = r"\d+(?:\.\d+)+"
    else:
        try:
            text = (root / source["file"]).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None
        pattern = source["regex"]
    found = re.search(pattern, text)
    return None if found is None else found[1] if found.groups() else found[0]


def detect(root: Path, descriptors: dict[str, dict]) -> list[dict]:
    """Frameworks present in the project or installed as plugins; runs no command unless version_from names one."""
    plugins = _plugins()
    out = []
    for fid, d in sorted(descriptors.items()):
        rule = d["detect"]
        hits = [p for p in rule.get("plugin_ids", []) if p in plugins]
        if not (hits or _on_disk(root, rule)):
            continue
        version = _version(root, rule.get("version_from")) or next((plugins[h] for h in hits if plugins[h]), None)
        inside = None if version is None else health.in_range(version, d["version_range"])
        out.append({"id": fid, "name": d["name"], "version": version, "range": d["version_range"], "in_range": inside,
                    "collisions": d.get("name_collisions", []), "guards": d.get("git_guards", [])})
    return out


def _on_disk(root: Path, rule: dict) -> bool:
    return any((root / x).is_dir() for x in rule.get("dirs", [])) or any((root / x).is_file() for x in rule.get("files", []))


def present(root: Path) -> list[dict]:
    """Detected descriptors by presence only (directories, files, plugin ids): no version command on the hook path."""
    descriptors, _ = load(root)
    plugins = _plugins()
    return [d for _, d in sorted(descriptors.items())
            if any(p in plugins for p in d["detect"].get("plugin_ids", [])) or _on_disk(root, d["detect"])]


def _reserved(path: str) -> bool:
    return path.rsplit("/", 1)[-1] == ".gitignore" or path.startswith(".ultra_flow/")


def _matches(path: str, globs: list[str]) -> bool:
    """gitignore-style: the last matching glob wins, and a leading ! takes the path back out."""
    hit = False
    for g in globs:
        if fnmatchcase(path, g.lstrip("!")):
            hit = not g.startswith("!")
    return hit and not _reserved(path)


def _show(root: Path, rev: str | None, path: str) -> str:
    if rev is None:
        try:
            return (root / path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return ""
    r = subprocess.run(["git", "show", f"{rev}:{path}"], cwd=root, capture_output=True, text=True, check=False)
    return r.stdout if r.returncode == 0 else ""


def _strip(text: str, blocks: list[dict]) -> str:
    for b in blocks:
        start = text.find(b["begin"])
        if start >= 0:
            end = text.find(b["end"], start + len(b["begin"]))
            text = text[:start] + (text[end:] if end >= 0 else "")
    return text


def exempt(root: Path, path: str) -> bool:
    """A write the pre-approval gate allows: the path is declared bookkeeping of a detected framework."""
    return _matches(path, [g for d in present(root) for g in d.get("bookkeeping_paths", [])])


def foreign(root: Path, paths: list[str], base: str | None = None, head: str | None = None) -> list[str]:
    """Changed paths that are foreign bookkeeping: a declared glob, or a marker-block file changed only inside its blocks."""
    found = present(root)
    if not found:
        return []
    globs = [g for d in found for g in d.get("bookkeeping_paths", [])]
    blocks = [b for d in found for b in d.get("marker_block", [])]
    out = []
    for path in paths:
        mine = [b for b in blocks if b["file"] == path]
        if _matches(path, globs) or mine and _strip(_show(root, base or "HEAD", path), mine) == _strip(_show(root, head, path), mine):
            out.append(path)
    return out


def overlaps(root: Path) -> list[str]:
    """Descriptor globs that match a product file: a path in the Files of an open change or a product glob of the profile."""
    from ultra_flow import config, journal, state
    from ultra_flow.contract import model

    found = present(root)
    _, product_globs, _ = config.product(root / ".ultra_flow")
    out = [f"{d['id']}: bookkeeping_paths match the product glob {g}" for d in found for g in product_globs or []
           if _matches(g, d.get("bookkeeping_paths", []))]
    for change in journal.open_changes(root / ".ultra_flow"):
        try:
            planned = model.files(state.read_json(root / ".ultra_flow" / "changes" / change / "contract.json"))
        except (OSError, ValueError, KeyError):
            continue
        out += [f"{d['id']}: bookkeeping_paths match {f}, a file of change {change}"
                for d in found for f in planned if _matches(f, d.get("bookkeeping_paths", []))]
    return out


def asking(root: Path) -> list[str]:
    """Detected frameworks with question_skills: their yes or no questions make a plain "yes" ambiguous."""
    return [d["id"] for d in present(root) if d.get("question_skills")]


def route(root: Path, skill: str, args: str = "") -> str | None:
    """The deny reason when `skill` is a lifecycle skill of a detected framework; technique skills pass.

    `applies_to = "uf_changes"` rules deny only when the arguments name a uf change of this project.
    """
    prefix, _, name = skill.rpartition(":")
    descriptors, _ = load(root)
    plugins = None
    words = re.findall(r"[\w.-]+", args or "")
    for d in descriptors.values():
        ids = d["detect"].get("plugin_ids", [])
        lifecycle = d.get("lifecycle", [])
        # a rule names either the whole namespaced command (gsd:quick from a project installer)
        # or the bare skill of the framework's plugin, under a prefix of the framework or none
        rules = [r for r in lifecycle if r["skill"] == skill] or (
            [r for r in lifecycle if r["skill"] == name] if not prefix or prefix in ids or prefix == d["id"] else [])
        if not rules:
            continue
        plugins = _plugins() if plugins is None else plugins
        if not (any(p in plugins for p in ids) or _on_disk(root, d["detect"])):
            continue
        for rule in rules:
            if rule.get("applies_to") and not any((root / ".ultra_flow" / "changes" / w).is_dir() for w in words):
                continue
            return f"uf: {skill} is replaced here: {rule['reason']}"
    return None


def mode(found: list[dict]) -> str:
    # ponytail: uf owns the process by default; `gates` mode per change arrives with E13 routing
    return "owner"


def line(f: dict) -> str:
    version = f["version"] or "unknown version"
    if f["in_range"] is False:
        return f"warning: {f['id']} {version} is outside {f['range']}: rerun the coexistence matrix"
    return f"{f['id']} {version} ({'inside' if f['in_range'] else 'version not checked against'} {f['range']})"


def rows(root: Path) -> list[dict]:
    """uf doctor rows: one per detected framework, descriptor problems, name collisions."""
    descriptors, problems = load(root)
    found = detect(root, descriptors)
    out = [{"id": "coexist", "status": "fail", "detail": p, "fix": "uf coexist validate"} for p in problems]
    for f in found:
        status = "warn" if f["in_range"] is False else "ok"
        out.append({"id": f"coexist:{f['id']}", "status": status, "detail": f"{line(f)}; mode {mode(found)}", "fix": ""})
        if f["guards"]:  # GSD guards its agent-* and worktree-agent-* branches; uf builders stay off them
            out.append({"id": f"coexist:{f['id']}:guards", "status": "ok", "detail": f"{f['id']} guards {', '.join(f['guards'])}", "fix": ""})
    collisions = sorted({n for f in found for n in f["collisions"]})
    if collisions:
        out.append({"id": "name-collisions", "status": "warn", "detail": ", ".join(collisions),
                    "fix": "call uf skills by their ultra_flow: prefix"})
    return out


def add(p: argparse.ArgumentParser) -> None:
    sub = p.add_subparsers(dest="action", required=True)
    v = sub.add_parser("validate", help="validate descriptors (default: shipped and project)")
    v.add_argument("path", nargs="*")
    v.add_argument("--project", dest="against_project", action="store_true", help="also report bookkeeping globs that match product files")
    sub.add_parser("detect", help="print detected frameworks, versions and the project mode").add_argument("--json", action="store_true")


def run(args: argparse.Namespace) -> int:
    root = Path(args.project)
    if args.action == "validate":
        found, problems = validate([Path(x) for x in args.path]) if args.path else load(root)
        if args.against_project:
            problems += overlaps(root)
        print("\n".join(f"uf: {p}" for p in problems) if problems else f"{len(found)} descriptors: ok")
        return int(bool(problems))
    descriptors, problems = load(root)
    found = detect(root, descriptors)
    if args.json:
        print(json.dumps({"frameworks": found, "mode": mode(found), "problems": problems}))
        return int(bool(problems))
    lines = [f"uf: {p}" for p in problems] + ([line(f) for f in found] or ["no other framework detected"])
    print("\n".join([*lines, f"mode: {mode(found)}"]))
    return int(bool(problems))
