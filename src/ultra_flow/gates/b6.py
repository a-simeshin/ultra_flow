"""B6: require a documented decision for each new dependency."""

import json
import re
import subprocess
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path

from ultra_flow import config, project
from ultra_flow.gates import evaluate_principle, size
from ultra_flow.scan.diff import working_lines

MANIFESTS = {"pom.xml", "build.gradle", "build.gradle.kts", "package.json", "pyproject.toml",
             "Cargo.toml", "go.mod", "Gemfile", "composer.json"}
LOCK = ".ultra_flow/uf.lock"
URL = re.compile(r"https?://[^\s)>]+")
VERSION = re.compile(r"(?<![\w.])v?\d+(?:\.\d+)*(?![\w])")


def _requirements(items):
    return {match[0] for item in items if isinstance(item, str)
            and (match := re.match(r"[\w][\w.-]*(?=[\s\[<>=!~@;]|$)", item.strip()))}


def _python(data):
    project_table = data.get("project", {})
    names = _requirements(project_table.get("dependencies", []))
    names.update(_requirements(data.get("build-system", {}).get("requires", [])))
    for table in (project_table.get("optional-dependencies", {}), data.get("dependency-groups", {})):
        for items in table.values():
            names.update(_requirements(items))
    poetry = data.get("tool", {}).get("poetry", {})
    for group in [poetry, *poetry.get("group", {}).values()]:
        names.update(group.get("dependencies", {}))
        names.update(group.get("dev-dependencies", {}))
    return names - {"python"}


def _go(text):
    names = set()
    block = False
    for line in text.splitlines():
        fields = line.partition("//")[0].split()
        if fields[:1] == ["require"]:
            fields = fields[1:]
            block = fields == ["("]
        elif fields == [")"]:
            block = False
        elif not block:
            continue
        if len(fields) >= 2:
            names.add(fields[0].strip('"'))
    return names


def _packages(name: str, text: str) -> set[str]:
    if not text.strip():
        return set()
    if name.endswith(".json"):
        data = json.loads(text)
        keys = ("require", "require-dev") if name == "composer.json" else (
            "dependencies", "devDependencies", "peerDependencies", "optionalDependencies")
        return {pkg for key in keys for pkg in data.get(key, {}) if name != "composer.json" or "/" in pkg}
    if name == "pyproject.toml":
        return _python(tomllib.loads(text))
    if name == "Cargo.toml":
        data = tomllib.loads(text)
        return {spec.get("package", pkg) if isinstance(spec, dict) else pkg
                for table in [data, data.get("workspace", {}), *data.get("target", {}).values()]
                for key in ("dependencies", "dev-dependencies", "build-dependencies")
                for pkg, spec in table.get(key, {}).items()}
    if name == "pom.xml":
        return {node.text.strip() for node in ET.fromstring(text).findall(".//{*}dependency/{*}artifactId") if node.text}
    if name.endswith(".csproj"):
        return {node.attrib["Include"] for node in ET.fromstring(text).iterfind(".//{*}PackageReference")
                if "Include" in node.attrib}
    if name == "go.mod":
        return _go(text)
    if name == "Gemfile":
        return set(re.findall(r"""(?m)^\s*gem[\s(]+['"]([^'"]+)""", text))
    if name.startswith("build.gradle"):
        return set(re.findall(r"""(?m)(?:^|[{;])\s*\w+[\s(]+['"][\w.-]+:([\w.-]+)(?=[:'"])""", text))
    return _requirements(text.splitlines())


def _before(root, base, path):
    result = subprocess.run(["git", "show", "--end-of-options", f"{base}:{path}", "--"],
                            cwd=root, capture_output=True, check=False)
    return result.stdout.decode("utf-8", errors="replace")


def _documented(section, package):
    token = re.compile(rf"(?<![\w./@-]){re.escape(package)}(?![\w./-])", re.IGNORECASE)
    for line in section.splitlines():
        plain = URL.sub("", line)
        if URL.search(line) and (match := token.search(plain)) and VERSION.search(plain, match.end()):
            return True
    return False


def _holds(root):
    path = config._read(root / project.STATE / "config.toml").get("b6", {}).get("tech_radar")
    if not path:
        return set()
    names = set()
    for line in (root / path).read_text(encoding="utf-8").splitlines():
        fields = re.findall(r"[\w@./-]+", line.partition("#")[0].lower())
        if len(fields) == 1 or "hold" in fields:
            names.update(fields)
    return names - {"hold"}


def check(root: Path, name: str, contract: dict) -> dict:
    base = contract.get("base_sha") or size.default_base(root)
    changes = working_lines(root, base)
    new, problems = set(), []
    manifest = pack = False
    for path in sorted(changes):
        file = root / path
        if file.name not in MANIFESTS and file.name != "pack.toml" and not file.match("requirements*.txt") and not file.match("*.csproj"):
            continue
        if file.is_symlink() or not file.is_file() or not file.stat().st_size:
            continue
        if file.name == "pack.toml":
            pack |= not _before(root, base, path)
            continue
        manifest = True
        try:
            current = _packages(file.name, file.read_text(encoding="utf-8"))
            new.update(current - _packages(file.name, _before(root, base, path)))
        except (ValueError, TypeError, AttributeError, ET.ParseError) as exc:
            problems.append(f"cannot parse {path}: {exc}")
    if manifest:
        design = root / "openspec/changes" / name / "design.md"
        text = design.read_text(encoding="utf-8") if design.is_file() else ""
        heading = re.search(r"(?m)^##[ \t]+Dependencies[ \t]*$", text)
        section = re.split(r"(?m)^#{1,2}\s", text[heading.end():], maxsplit=1)[0] if heading else ""
        missing = sorted(pkg for pkg in new if not _documented(section, pkg))
        if not heading or missing:
            problems.append("design.md needs ## Dependencies with version and documentation link"
                            + (": " + ", ".join(missing) if missing else ""))
        if new:
            try:
                held = _holds(root)
            except (OSError, ValueError, TypeError) as exc:
                problems.append(f"cannot read tech radar: {exc}")
            else:
                if blocked := sorted(pkg for pkg in new if pkg.lower() in held):
                    problems.append("tech radar hold: " + ", ".join(blocked))
    if (pack or any(pkg.startswith("uf-") for pkg in new)) and LOCK not in changes:
        problems.append(f"adding a pack requires updating {LOCK}")
    if problems:
        return {"verdict": "fail", "reason": "B6: " + "; ".join(problems)}
    return {"verdict": "pass"}


def evaluate(p: project.Project, name: str, contract: dict) -> dict | None:
    return evaluate_principle(p, name, "b6", lambda _: check(p.root, name, contract))
