import json
import re
from pathlib import Path

from ultra_flow import config
from ultra_flow.project import Project


def _text(path):
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def _specificity(code, selectors):
    return max((len(s) for s in selectors if code.startswith(s)), default=0 if "ALL" in selectors else -1)


def _ruff(settings):
    lint = settings.get("lint", settings)
    selected = lint.get("select", []) + lint.get("extend-select", [])
    ignored = lint.get("ignore", []) + lint.get("extend-ignore", [])
    for number in range(100, 108):
        code = f"D{number}"
        if _specificity(code, selected) > _specificity(code, ignored):
            yield code


def _revive(path):
    if path.suffix in {".json", ".toml"}:
        data = json.loads(_text(path)) if path.suffix == ".json" else config._read(path)
        linters = data.get("linters", {})
        settings = linters.get("settings", data.get("linters-settings", {}))
        rules = settings.get("revive", {}).get("rules", [])
        enabled = "revive" in linters.get("enable", []) or linters.get("default") == "all" or linters.get("enable-all")
        return enabled and "revive" not in linters.get("disable", []) and any(
            rule.get("name") == "exported" and not rule.get("disabled") for rule in rules
        )
    text = re.sub(r"(?m)#.*", "", _text(path)).replace('"', "").replace("'", "")
    listed = r":\s*(?:\[[^\]]*\brevive\b|(?:-\s*\S+\s+)*-\s*revive\b)"
    if re.search(r"(?m)^ *disable" + listed, text):
        return False
    if not (re.search(r"(?m)^ *enable" + listed, text) or re.search(r"(?m)^ *(?:default: *all|enable-all: *true)\b", text)):
        return False
    section = re.search(r"(?m)^( *)revive:[ \t]*\n((?:\1 +.*\n|\n)*)", text + "\n")
    if not section:
        return False
    for rule in re.split(r"(?m)^ *- *name: *", section[2])[1:]:
        if re.match(r"exported\b", rule) and not re.search(r"disabled:\s*true", rule):
            return True
    return False


def _source(path):
    return re.sub(r"/\*.*?\*/|//[^\n]*", "", _text(path), flags=re.DOTALL)


def _xml(path):
    return re.sub(r"<!--.*?-->", "", _text(path), flags=re.DOTALL)


def _rust(path):
    for level, rules in re.findall(r"#!?\s*\[\s*(deny|warn|forbid)\s*\(([^)]*)\)", _source(path)):
        if level == "deny" and re.search(r"\bmissing_docs\b", rules):
            yield "deny(missing_docs)"
        if "clippy::missing_docs_in_private_items" in rules:
            yield "clippy::missing_docs_in_private_items"


def _java(path):
    gradle = path.name.startswith("build.gradle")
    text = _source(path) if gradle else _xml(path)
    for rule in ("MissingJavadocMethod", "JavadocType"):
        if re.search(rf"""<module\s+[^>]*\bname\s*=\s*['"](?:[\w.]+\.)?{rule}(?:Check)?['"]""", text):
            yield rule
    if (gradle or path.name == "pom.xml") and re.search(r"-Xdoclint\b(?!:none)", text) and re.search(r"-Werror\b", text):
        yield "-Xdoclint with -Werror"


def _rules(root: Path):
    pyproject = config._read(root / "pyproject.toml")
    for name, settings in (("pyproject.toml", pyproject.get("tool", {}).get("ruff", {})),
                           ("ruff.toml", config._read(root / "ruff.toml"))):
        codes = list(_ruff(settings))
        if codes:
            yield name, "Ruff " + ", ".join(codes)

    clippy = config._read(root / "Cargo.toml").get("lints", {}).get("clippy", {})
    level = clippy.get("missing_docs_in_private_items")
    if isinstance(level, dict):
        level = level.get("level")
    if level in ("warn", "deny", "forbid"):
        yield "Cargo.toml", "clippy::missing_docs_in_private_items"

    for path in sorted(root.glob(".golangci.*")):
        if path.is_file() and _revive(path):
            yield path.name, "revive exported"

    for path in [*sorted(root.glob(".eslintrc*")), *sorted(root.glob("eslint.config.*")), root / "package.json"]:
        text = _source(path)
        if re.search(r"""['"]?jsdoc/require-jsdoc['"]?\s*:\s*\[?\s*['"]?(?:error|warn|1|2)\b""", text):
            yield path.name, "jsdoc/require-jsdoc"

    for folder, dirs, files in root.walk():
        dirs[:] = sorted(d for d in dirs if d not in {".git", ".ultra_flow", ".venv", "node_modules", "target", "vendor", "build"})
        for name in sorted(files):
            if not (name.endswith((".rs", ".xml")) or name.startswith("build.gradle")):
                continue
            path = folder / name
            if path.is_symlink():
                continue
            rules = _rust(path) if name.endswith(".rs") else _java(path)
            for rule in dict.fromkeys(rules):
                yield path.relative_to(root).as_posix(), rule


def linters(project, t):
    conflicts = [f"{file}: {rule}" for file, rule in _rules(project.root)]
    if not conflicts:
        return "ok", t("No documentation rules conflict with B11"), ""
    return "warn", ", ".join(conflicts), t("Choose whether to keep B11 or require documentation comments.")


def _published(root):
    metadata = config._read(root / "pyproject.toml").get("project", {})
    if metadata.get("name") and (metadata.get("classifiers") or any(
        re.search(r"gh-action-pypi-publish|(?:uv|poetry|pdm|hatch) publish|twine upload", _text(path))
        for path in (root / ".github/workflows").glob("*.y*ml")
    )):
        return True
    cargo = config._read(root / "Cargo.toml")
    if "package" in cargo and cargo["package"].get("publish") is not False:
        return True
    package = root / "package.json"
    if package.is_file() and json.loads(_text(package)).get("private") is not True:
        return True
    pom = _xml(root / "pom.xml")
    if re.search(r"<distributionManagement\b", pom):
        return True
    module = re.search(r'(?m)^\s*module\s+"?([\w.-]+)/', _text(root / "go.mod"))
    return bool(module and "." in module[1] and not module[1].endswith((".local", ".internal", ".invalid", ".test")))


def published_library_warning(project: Project) -> str | None:
    if _published(project.root):
        return "With B11 enabled, docs.rs, pkg.go.dev or Javadoc will show signatures only."
    return None
