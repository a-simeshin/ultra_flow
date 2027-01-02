"""Inspect a checkout and propose settings; apply them only after the human approved the proposal."""

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import tomllib
from datetime import UTC, datetime
from fnmatch import fnmatchcase
from pathlib import Path

from ultra_flow import __version__, approval, config, config_cli, config_set, context, profile_cli, state, visual
from ultra_flow import profiles as disciplines
from ultra_flow.principles import config as selection
from ultra_flow.principles.b11 import published_library_warning
from ultra_flow.principles.registry import PRINCIPLES
from ultra_flow.project import STATE, Project
from ultra_flow.run import command_timeout, run_project_command
from ultra_flow.scan.b1 import LOCKFILES, TEST_DIRS, TEST_FILES
from ultra_flow.stacks.detect import MANIFESTS, SKIP, manifest_dependencies

PRODUCTS = {
    "software": "code and contracts", "data": "models, schemas and DAGs", "analytics": "notebooks and queries",
    "architecture": "ADRs and diagrams", "ui": "components and design tokens", "infra": "infrastructure manifests",
    "ml": "training code and evaluation specs", "qa": "test cases and checklists", "product": "PRDs and acceptance criteria",
    "docs": "documents",
}
SOFTWARE = {"pom.xml", "package.json", "go.mod", "Cargo.toml", "pyproject.toml"}


def _text(path):
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


LAYER_DIRS = {"ports": "ports", "adapters": "adapters", "fakes": "fakes", "memory": "fakes",
              "domain": "service", "service": "service", "services": "service"}
TIER_DIRS = {"unit": "fast", "integration": "slow", "e2e": "slow"}


def detect(project, fallback=None):
    """Scan once for profile roots, B1 exclusions and layer and test paths. Only setup needs a fallback."""
    root = project.root
    indicators = {}
    available = disciplines.names(project.state)
    builtin_infra = available.get("infra") == disciplines.find(None, "infra")
    for name in available:
        data, _ = disciplines.resolve(project.state, name)
        if "indicators" in data:
            indicators[name] = data["indicators"]
    candidates = {key: [] for key in ("ports", "adapters", "fakes", "service", "fast", "slow", "contract")}
    matches = set()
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
            key = LAYER_DIRS.get(directory) or TIER_DIRS.get(directory)
            if folder.name == "tests" and directory in ("support", "contract"):
                key = "fakes" if directory == "support" else "contract"
            if key:
                candidates[key].append((folder / directory).relative_to(root).as_posix())
            if re.fullmatch(r"e2e|specs?|integration|[\w-]+[-_]tests?", directory, re.IGNORECASE):
                exclude.add((folder / directory).relative_to(root).as_posix() + "/**")
        if fallback is not None and "pyproject.toml" in names:
            pytest = config._read(folder / "pyproject.toml").get("tool", {}).get("pytest", {})
            paths = pytest.get("ini_options", pytest).get("testpaths", [])
            for path in paths.split() if isinstance(paths, str) else paths:
                if path and path != "." and not Path(path).anchor and ".." not in Path(path).parts:
                    exclude.add((folder / path).relative_to(root).as_posix() + "/**")
        dependencies = manifest_dependencies(folder, names & MANIFESTS)
        for profile, rules in indicators.items():
            if any(dep.lower() in dependencies for dep in rules.get("dependencies", [])) or any(
                fnmatchcase((folder / name).relative_to(root).as_posix() if "/" in glob else name, glob)
                for glob in rules.get("globs", []) for name in names
            ):
                matches.add((folder, profile))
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
        for name in names:
            if name.endswith((".yaml", ".yml")):
                body = _text(folder / name)
                if builtin_infra and re.search(r"(?m)^apiVersion:", body) and re.search(r"(?m)^kind:", body):
                    matches.add((folder, "infra"))
                if re.search(r"(?m)^hydra:", body):
                    roots.add((folder, "ml"))
        if names & {"dvc.yaml", "MLproject"} or "hydra" in dirs or dependencies & {
            "torch", "sklearn", "scikit-learn", "mlflow"
        }:
            roots.add((folder, "ml"))
        if (".feature" in suffixes or folder.name.lower() in {"testcases", "test-cases", "test_cases"}
                or any(re.match(r"(testrail|qase|allure|testit)\b", n, re.IGNORECASE) for n in names)):
            roots.add((folder, "qa"))
        if "PRODUCT.md" in names or folder.name == "requirements" or (folder.name == "prd" and folder.parent.name == "docs"):
            roots.add((folder, "product"))
    roots = matches | {(folder, name) for folder, name in roots if name not in indicators}
    if not roots and has_markdown and markdown_only and "docs" not in indicators:
        roots.add((root, "docs"))
    if not roots and fallback is not None:
        roots.update((root, name) for name in fallback or ["software"])
    if {profile for _, profile in roots} == {"software"}:
        exclude.update(("docs/**", "*.md"))
    paths = {}
    for folder, name in sorted(roots):
        paths.setdefault(project.rel(folder), []).append(name)
    return paths, sorted(exclude), candidates


TARGETS = {
    "test:fast": "fast", "test:unit": "fast", "test": "fast", "test:full": "full", "check": "full", "build": "full",
    "lint": "lint", "format": "format", "fmt": "format", "bootstrap": "bootstrap", "setup": "bootstrap",
}


def _ci_lines(root):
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


def _lines(root):
    yield from _ci_lines(root)
    for path in sorted(root.glob("README*")):
        for body in re.findall(r"(?ms)^`{3}(?:sh|shell|bash|console|zsh)?[ \t]*\n(.*?)^`{3}", _text(path)):
            for line in body.splitlines():
                yield line.strip().removeprefix("$ ")


def _test_candidates(root, paths):
    """Suggest commands for review only. CI marker selections outrank directory names."""
    def globs(key):
        return [path + "/**" for path in sorted(paths[key])]

    def suite(key):
        return shlex.join(["pytest", *sorted(paths[key])]) if paths[key] else ""

    layers = {key: globs(key) for key in ("ports", "adapters", "fakes", "service")}
    layers["contract_command"] = suite("contract")
    tests = {"fast_command": suite("fast"), "slow_command": suite("slow"), "slow_paths": globs("slow"),
             "fast_budget_s": 1.0, "command_timeout_s": command_timeout(root / STATE)}
    for line in _ci_lines(root):
        cmd = line.strip()
        if cmd[:1] in ("'", '"') and cmd.endswith(cmd[0]):
            cmd = cmd[1:-1]
        if re.fullmatch(r"""[\w./:@= +,'"-]+""", cmd) and (tier := _pytest_tier(cmd)):
            tests[tier + "_command"] = cmd
    return {"layers": layers, "tests": tests}


def _pytest_tier(cmd):
    if not re.match(r"^(?:(?:uv run|poetry run) )?(?:python3? -m )?pytest ", cmd):
        return None
    match = re.search(r""" -m[ =]['"]?(not )?(fast|unit|slow|integration|e2e)\b""", cmd)
    if match:
        fast = (match[2] in ("fast", "unit")) != bool(match[1])
        return "fast" if fast else "slow"
    return None


def _classify(cmd):
    # Only simple, recognisable project commands qualify. Never run arbitrary shell snippets from prose.
    if re.fullmatch(r"(?:uv sync|npm ci|(?:npm|pnpm|yarn|poetry) install|pip install -r [\w./-]+)(?: .*)?", cmd):
        return "bootstrap"
    if tier := _pytest_tier(cmd):
        return tier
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
        if kind and kind != "slow":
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
    installed = context.wiki_installed(project.root)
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
            "explanation": {name: f"{PRODUCTS.get(name, name)}: {p.principle}." for name in applicable},
        }
    return entries


def _path_commands(project, folder, cache):
    if folder not in cache:
        commands = _path_commands(project, folder.parent, cache).copy()
        prefix = f"cd {shlex.quote('./' + project.rel(folder))} && "
        commands.update({kind: prefix + cmd for kind, cmd in _commands(folder).items()})
        cache[folder] = commands
    return cache[folder]


def _role_defaults():
    role = profile_cli.answers().get("role", "")
    if not isinstance(role, str) or not role:
        return {}
    key = re.sub(r"[ _-]+", "-", role.strip().lower()).replace("devops-and-sre", "devops-sre")
    roles = config._read(Path(__file__).parent / "bundle/roles.toml")
    return {"role": key, **roles[key]} if key in roles else {}


def _setup(project, fallback):
    detected, exclusions, directories = detect(project, fallback)
    candidates = _test_candidates(project.root, directories)
    previous = selection.read(project.state)
    for key in candidates:
        candidates[key].update(previous.get(key, {}))
    profiles = sorted({name for names in detected.values() for name in names})
    paths = [{"path": rel, "glob": "**" if rel == "." else f"{rel}/**", "profile": names[0], "profiles": names}
             for rel, names in detected.items()]
    return profiles, paths, exclusions, candidates


def _inspect(project):
    defaults = _role_defaults()
    profiles, paths, exclusions, test_settings = _setup(project, defaults.get("profiles", []))
    principles = _principles(project, profiles)
    results = {}
    commands = {project.root: _commands(project.root)}
    for entry in paths:
        folder = project.root / entry["path"]
        entry["results"] = {}
        print(f"{entry['path']} ({', '.join(entry['profiles'])})")
        if "software" in entry["profiles"] and principles["B11"]["mode"] != "off":
            warning = published_library_warning(Project(folder, project.state))
            if warning:
                print(warning)
        candidates = _path_commands(project, folder, commands)
        for kind in ("bootstrap", "fast", "full", "lint", "format"):
            if kind not in candidates:
                continue
            cmd = candidates[kind]
            if cmd not in results:
                result = run_project_command(project, kind, cmd)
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
    return {**({"role_defaults": defaults} if defaults else {}), "profiles": profiles, "paths": paths,
            "principles": principles, "b1": {"limit": 200, "exclude": exclusions},
            **test_settings, "visual": {"style": visual.style(project.root)}}


class NotApproved(ValueError):
    pass


def _version_range() -> str:
    major, minor = (int(n) for n in __version__.split(".")[:2])
    return f">={major}.{minor},<{major + 1}"


def _settings(project, data, by):
    """Write principles.toml and config.toml from a proposal: each principle records who selected it and when."""
    at = datetime.now(UTC).isoformat(timespec="seconds")
    principles = {pid: {"enabled": e["enabled"], "mode": e["mode"], "selected_by": by, "selected_at": at}
                  for pid, e in data.get("principles", {}).items()}
    test_settings = {key: data[key] for key in ("layers", "tests") if key in data}
    selection.write(project.state, {**test_settings,
                                    "schema_version": selection.SCHEMA_VERSION, "principles": principles,
                                    "b1": data.get("b1", {"limit": 200, "exclude": []})})
    paths = [{k: v for k, v in entry.items() if k != "results"} for entry in data.get("paths", [])]
    current = config._read(project.state / "config.toml")
    settings = {"paths": paths, "language": {"artifacts": "en"}, "uf_version": _version_range()}
    if "visual" in data:
        settings["visual"] = data["visual"]
    config_set._write(project.state / "config.toml", config_set._merge(current, settings))


def apply_proposal(project, proposal_path=None, *, runtime=None):
    """Apply an approved setup (or later relaxation) proposal; refuse unless the approval binds its current hash."""
    proposal = proposal_path or project.state / approval.SETUP
    request = state.read_json(project.state / approval.SETUP_PENDING) if (project.state / approval.SETUP_PENDING).is_file() else {}
    if not proposal.is_file():
        raise NotApproved("no setup proposal: run uf init --propose first")
    if request.get("status") != "approved":
        nonce = request.get("nonce", "<nonce>")
        raise NotApproved(f"the setup proposal is not approved.\n\nNext\nType `approve setup {nonce}` in chat, "
                          "or run /ultra_flow:approve setup, then repeat uf init --apply.")
    if state.content_hash([proposal]) != request.get("hash"):
        raise NotApproved("the setup proposal changed after approval.\n\nNext\nRun uf init --propose again and approve the new proposal.")
    data = tomllib.loads(proposal.read_text(encoding="utf-8"))
    if "principles" not in data:
        raise NotApproved("the proposal has no settings to apply (is this a Git repository?)")
    if runtime:
        _review_models(project, runtime)
    _settings(project, data, request.get("approver") or "phrase")
    proposal.unlink()
    (project.state / approval.SETUP_PENDING).unlink()


def _defaults(project):
    profiles, paths, exclusions, test_settings = _setup(project, [])
    _settings(project, {**test_settings, "principles": _principles(project, profiles), "paths": paths,
                        "b1": {"limit": 200, "exclude": exclusions}}, "defaults")


def _review_models(project, runtime):
    choices = config_set.review_choices(runtime)
    if not choices:
        print(f"Review models for {runtime} are unverified. Use the session model only.")
        return
    question = f"Which review models for {runtime} ({', '.join(choices)})? Use [] for the session model only."
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        example = json.dumps(choices[:1])
        print(f"{question} Example: uf config set review.models '{example}' --runtime {runtime}")
        return
    answer = input(f"{question} Enter comma-separated IDs or press Enter to keep the current setting: ").strip()
    if answer:
        models = [] if answer == "[]" else [m.strip() for m in answer.split(",")]
        print(config_set.set_value(project.state, "review.models", json.dumps(models), runtime=runtime))


def add(parser):
    config_cli.add_runtime(parser)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--propose", action="store_true", help="inspect the checkout and write a proposal")
    action.add_argument("--apply", action="store_true", help="apply the proposal the human approved")
    action.add_argument("--defaults", action="store_true", help="apply registry defaults (CI or a human at a terminal only)")
    parser.add_argument("-C", dest="project", metavar="PATH", default=argparse.SUPPRESS)


def run(args):
    root = Path(args.project).resolve()
    project = Project(root, root / STATE)
    if args.apply or args.defaults:
        try:
            if args.defaults:
                # Agent shell tools have no TTY: only CI or a human at a terminal applies defaults without approval.
                if "CI" not in os.environ and not (sys.stdin.isatty() and sys.stdout.isatty()):
                    raise NotApproved("uf init --defaults runs only in CI or at a terminal.\n\nNext\n"
                                      "Run uf init --propose and approve the proposal in chat.")
                if "CI" not in os.environ:
                    _review_models(project, args.runtime)
                _defaults(project)
            else:
                apply_proposal(project, runtime=args.runtime)
        except (NotApproved, OSError, ValueError) as exc:
            print(f"uf: {exc}", file=sys.stderr)
            return 1
        print(f"Wrote {project.state / selection.FILE} and {project.state / 'config.toml'}.")
        return 0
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
