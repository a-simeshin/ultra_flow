"""Inspect a checkout and propose settings without activating them."""

import argparse
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

from ultra_flow import approval, coexist, config, config_set, state
from ultra_flow.principles import config as selection
from ultra_flow.principles.b11 import published_library_warning
from ultra_flow.principles.doctor import TIMEOUT
from ultra_flow.principles.registry import PRINCIPLES
from ultra_flow.project import STATE, Project
from ultra_flow.run import run_project_command
from ultra_flow.scan.b1 import LOCKFILES, TEST_DIRS, TEST_FILES
from ultra_flow.stacks.detect import SKIP, _dependencies

PRODUCTS = {
    "software": "code and contracts", "data": "models, schemas and DAGs", "analytics": "notebooks and queries",
    "architecture": "ADRs and diagrams", "ui": "components and design tokens", "infra": "infrastructure manifests",
    "ml": "training code and evaluation specs", "qa": "test cases and checklists", "product": "PRDs and acceptance criteria",
    "docs": "documents",
}
SOFTWARE = {"pom.xml", "package.json", "go.mod", "Cargo.toml", "pyproject.toml"}


def _text(path):
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def _detect(root):
    roots = set()
    exclude = {"src/test/**", "openspec/**", ".ultra_flow/**", *LOCKFILES, *TEST_FILES, *(f"{d}/**" for d in TEST_DIRS)}
    markdown_only = True
    has_markdown = False
    for folder, dirs, files in root.walk():
        dirs[:] = sorted(set(dirs) - SKIP - {".pytest_cache", ".ruff_cache", ".mypy_cache"})
        names = {name for name in files if not (folder / name).is_symlink()}
        suffixes = {Path(name).suffix.lower() for name in names}
        has_markdown |= ".md" in suffixes
        markdown_only &= all(name.startswith(".") or name.lower().endswith(".md") for name in names)
        for directory in dirs:
            if re.fullmatch(r"e2e|specs?|integration|[\w-]+[-_]tests?", directory, re.IGNORECASE):
                exclude.add((folder / directory).relative_to(root).as_posix() + "/**")
        if "pyproject.toml" in names:
            pytest = config._read(folder / "pyproject.toml").get("tool", {}).get("pytest", {})
            paths = pytest.get("ini_options", pytest).get("testpaths", [])
            for path in paths.split() if isinstance(paths, str) else paths:
                if path and path != "." and not Path(path).anchor and ".." not in Path(path).parts:
                    exclude.add((folder / path).relative_to(root).as_posix() + "/**")
        if names & SOFTWARE:
            roots.add((folder, "software"))
        if "dbt_project.yml" in names or (folder.name == "dags" and ".py" in suffixes):
            roots.add((folder, "data"))
        if ".ipynb" in suffixes:
            roots.add((folder, "analytics"))
        if (names & {"mkdocs.yml", "workspace.dsl", "structurizr.dsl"} or "structurizr" in dirs or ".structurizr" in dirs
                or folder.name == "adr" and folder.parent.name == "docs"):
            roots.add((folder, "architecture"))
        if suffixes & {".tsx", ".jsx", ".vue", ".svelte", ".astro"}:
            roots.add((folder, "ui"))
        if ".tf" in suffixes or "Dockerfile" in names:
            roots.add((folder, "infra"))
        for name in names:
            if name.endswith((".yaml", ".yml")):
                body = _text(folder / name)
                if re.search(r"(?m)^apiVersion:", body) and re.search(r"(?m)^kind:", body):
                    roots.add((folder, "infra"))
                if re.search(r"(?m)^hydra:", body):
                    roots.add((folder, "ml"))
        if names & {"dvc.yaml", "MLproject"} or "hydra" in dirs or any(
            _dependencies(folder / name) & {"torch", "sklearn", "scikit-learn", "mlflow"}
            for name in names & {"requirements.txt", "pyproject.toml"}
        ):
            roots.add((folder, "ml"))
        if (".feature" in suffixes or folder.name.lower() in {"testcases", "test-cases", "test_cases"}
                or any(re.match(r"(testrail|qase|allure|testit)\b", n, re.IGNORECASE) for n in names)):
            roots.add((folder, "qa"))
        if "PRODUCT.md" in names or folder.name == "requirements" or (folder.name == "prd" and folder.parent.name == "docs"):
            roots.add((folder, "product"))
    if not roots:
        roots.add((root, "docs" if has_markdown and markdown_only else "software"))
    if {profile for _, profile in roots} == {"software"}:
        exclude.update(("docs/**", "*.md"))
    return sorted(roots), sorted(exclude)


TARGETS = {
    "test:fast": "fast", "test:unit": "fast", "test": "fast", "test:full": "full", "check": "full", "build": "full",
    "lint": "lint", "format": "format", "fmt": "format", "bootstrap": "bootstrap", "setup": "bootstrap",
}


def _lines(root):
    for path in [*sorted((root / ".github/workflows").glob("*.y*ml")), root / ".gitlab-ci.yml"]:
        block = None
        for line in _text(path).splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            indent = len(line) - len(line.lstrip())
            if block is not None and (indent > block or indent == block and line.lstrip().startswith("- ")):
                yield line.strip().removeprefix("- ")
                continue
            block = None
            if match := re.match(r"\s*(?:-\s+)?(?:run|script):\s*(.*)", line):
                if match[1] in ("", "|", ">", "|-", ">-"):
                    block = indent
                elif match[1].startswith("[") and match[1].endswith("]"):
                    yield from match[1][1:-1].split(",")
                else:
                    yield match[1]
    for path in sorted(root.glob("README*")):
        for body in re.findall(r"(?ms)^`{3}(?:sh|shell|bash|console|zsh)?[ \t]*\n(.*?)^`{3}", _text(path)):
            for line in body.splitlines():
                yield line.strip().removeprefix("$ ")


def _classify(cmd):
    # Only simple, recognisable project commands qualify. Never run arbitrary shell snippets from prose.
    if re.fullmatch(r"(?:uv sync|npm ci|(?:npm|pnpm|yarn|poetry) install|pip install -r [\w./-]+)(?: .*)?", cmd):
        return "bootstrap"
    command = re.sub(r"^(?:uv run|poetry run|python3? -m|npx) ", "", cmd)
    tool, _, args = command.partition(" ")
    if tool in {"make", "npm", "yarn", "pnpm", "cargo", "go", "mvn", "./gradlew", "./mvnw"}:
        return TARGETS.get(args.removeprefix("run ").partition(" ")[0]) or ("full" if args == "verify" else None)
    if tool.startswith("./"):
        return TARGETS.get(Path(tool).stem)
    if tool == "ruff":
        return "format" if args.startswith("format") else "lint"
    return {"pytest": "fast", "unittest": "fast", "eslint": "lint", "black": "format",
            "prettier": "format", "mypy": "lint", "tox": "full"}.get(tool)


def _commands(root):
    commands = {}
    targets = set(re.findall(r"^([\w-]+)\s*:", _text(root / "Makefile"), re.MULTILINE))
    scripts = json.loads(_text(root / "package.json") or "{}").get("scripts", {})
    for source, prefix in ((targets, "make"), (scripts, "npm run")):
        for name, kind in TARGETS.items():
            if name in source:
                commands.setdefault(kind, f"{prefix} {name}")
    for line in _lines(root):
        cmd = line.strip().strip("'\"")
        if not re.fullmatch(r"[\w./:@= +,-]+", cmd):
            continue
        kind = _classify(cmd)
        if kind:
            commands.setdefault(kind, cmd)
    tools = config._read(root / "pyproject.toml").get("tool", {})
    if "pytest" in tools:
        commands.setdefault("fast", "pytest")
    if "ruff" in tools:
        commands.setdefault("lint", "ruff check .")
        commands.setdefault("format", "ruff format --check .")
    if "black" in tools:
        commands.setdefault("format", "black --check .")
    if "fast" in commands or "full" in commands:
        commands.setdefault("fast", commands.get("full"))
        commands.setdefault("full", commands["fast"])
    return commands


def _principles(project, profiles):
    previous = selection.read(project.state).get("principles", {})
    installed = "okf-wiki" in coexist._plugins()
    entries = {}
    for p in sorted(PRINCIPLES, key=lambda rule: rule.group):
        if p.group == "mechanism" or (p.id == "B10" and not installed):
            continue
        applicable = [name for name in profiles if p.scope in ("core", "any", name)]
        if not applicable:
            continue
        existing = previous.get(p.id, {})
        enabled = existing.get("enabled", p.group != "strict")
        mode = existing.get("mode", p.default_mode if p.default_mode != "off" else "block")
        entries[p.id] = {
            "group": p.group, "enabled": enabled, "mode": mode if enabled else "off",
            "explanation": {name: f"{PRODUCTS[name]}: {p.principle}." for name in applicable},
        }
    return entries


def _path_commands(project, folder, cache):
    if folder not in cache:
        commands = _path_commands(project, folder.parent, cache).copy()
        prefix = f"cd {shlex.quote('./' + project.rel(folder))} && "
        commands.update({kind: prefix + cmd for kind, cmd in _commands(folder).items()})
        cache[folder] = commands
    return cache[folder]


def _inspect(project):
    roots, exclusions = _detect(project.root)
    profiles = sorted({profile for _, profile in roots})
    principles = _principles(project, profiles)
    paths = []
    results = {}
    commands = {project.root: _commands(project.root)}
    for folder, profile in roots:
        relative = project.rel(folder)
        entry = {"path": relative, "glob": "**" if relative == "." else f"{relative}/**", "profile": profile, "results": {}}
        paths.append(entry)
        print(f"{relative} ({profile})")
        if profile == "software" and principles["B11"]["mode"] != "off":
            warning = published_library_warning(Project(folder, project.state))
            if warning:
                print(warning)
        candidates = _path_commands(project, folder, commands)
        for kind in ("bootstrap", "fast", "full", "lint", "format"):
            if kind not in candidates:
                continue
            cmd = candidates[kind]
            if cmd not in results:
                result = run_project_command(project, kind, cmd, TIMEOUT)
                results[cmd] = {"exit_code": result.exit_code, "duration": result.duration}
            target, runs = entry, entry["results"]
            label = kind
            if kind in ("fast", "full"):
                target = entry.setdefault("check", {})
                runs = runs.setdefault("check", {})
                label = f"check.{kind}"
            target[kind] = cmd
            runs[kind] = results[cmd]
            print(f"  {label}: {cmd} (exit {results[cmd]['exit_code']}, {results[cmd]['duration']:.2f}s)")
    for group in ("core", "recommended", "strict"):
        enabled = [key for key, value in principles.items() if value["group"] == group and value["enabled"]]
        print(f"{group.capitalize()} enabled: {', '.join(enabled) or 'none'}")
    return {"profiles": profiles, "paths": paths, "principles": principles, "b1": {"limit": 200, "exclude": exclusions},
            "layer_map": [], "t4": {"budget_seconds": 1}}


def add(parser):
    parser.add_argument("--propose", action="store_true", required=True)
    parser.add_argument("-C", dest="project", metavar="PATH", default=argparse.SUPPRESS)


def run(args):
    root = Path(args.project).resolve()
    project = Project(root, root / STATE)
    try:
        git = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=root, capture_output=True, text=True, check=False)
        if git.stdout.strip() == "true":
            data = _inspect(project)
        else:
            data = {"items": ["git init"]}
            print("This directory needs a Git repository. First run `git init`, then repeat setup.")
        proposal = project.state / approval.SETUP
        config_set._write(proposal, data)
        state.ensure_runs_dir(state.runs_dir(project.state))
        request = approval.pending_request(state.content_hash([proposal]))
        state.write_json(project.state / approval.SETUP_PENDING, request)
        print(f"\nNext\nReview {proposal} and type `approve setup {request['nonce']}` in chat to approve it.")
        return 0
    except (OSError, ValueError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
