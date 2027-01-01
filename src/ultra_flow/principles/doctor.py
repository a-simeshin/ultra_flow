"""Readiness checks for the project's selected principles."""

import gettext
import json
import re
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from ultra_flow import approval_cli, coexist, config, junit, sources, state
from ultra_flow.doctor_platform import check_platform
from ultra_flow.principles import config as selection
from ultra_flow.principles.b11 import linters
from ultra_flow.principles.registry import PRINCIPLES
from ultra_flow.project import STATE, V1_MESSAGE, Project, find, is_v1_installed
from ultra_flow.run import run_project_command


def valid_command(cmd):
    return isinstance(cmd, str) and cmd.strip() or isinstance(cmd, list) and cmd and all(isinstance(a, str) for a in cmd)


def commands(project, t):
    paths = config._read(project.state / "config.toml").get("paths", [])
    details = []
    failed = not paths
    for index, entry in enumerate(paths):
        if not isinstance(entry, dict) or not entry.get("glob") or not entry.get("profile"):
            details.append(t("paths[{index}] needs glob and profile").format(index=index))
            failed = True
            continue
        checks = entry.get("check", {})
        for kind in ("fast", "full"):
            label = f"{entry['profile']} {entry['glob']} check.{kind}"
            cmd = checks.get(kind) if isinstance(checks, dict) else None
            if not valid_command(cmd):
                details.append(f"{label}: " + t("missing or invalid command"))
                failed = True
                continue
            result = run_project_command(project, f"{index}-{kind}", cmd, checks.get(f"{kind}_timeout_s"))
            detail = f"{label}: {cmd if isinstance(cmd, str) else ' '.join(cmd)}"
            if result.detail:
                detail += f" ({result.detail})"
            if result.exit_code:
                failed = True
                detail += t(" (exit {code}, log {log})").format(code=result.exit_code, log=result.log_path)
            details.append(detail)
    return ("fail" if failed else "ok", ", ".join(details) or t("No [[paths]] with check.fast and check.full"),
            t("Edit .ultra_flow/config.toml and rerun uf doctor") if failed else "")


def machine_results(project, t):
    cfg = config.load(project.state)
    paths = cfg.get("paths", ([],))[0]
    if not paths:
        return "fail", t("No [[paths]] with check.fast"), t("Configure check.fast and check.junit or a JSON converter")
    details = []
    fixes = []
    for index, entry in enumerate(paths):
        checks = entry.get("check", {}) if isinstance(entry, dict) else {}
        if not isinstance(checks, dict) or not valid_command(checks.get("fast")):
            details.append(f"paths[{index}]: " + t("missing or invalid check.fast"))
            fixes.append(t("Configure check.fast"))
            continue
        settings = cfg | {f"check.{key}": (value, "project") for key, value in checks.items()}
        started = time.time_ns()
        run = run_project_command(project, f"{index}-a5", checks["fast"], checks.get("fast_timeout_s"))
        try:
            reports = settings.get("check.junit", (None,))[0]
            if settings.get("check.result_format", ("junit",))[0] == "junit" and not reports:
                raise ValueError(t("missing check.junit"))
            result = junit.parse_check(settings, reports, cwd=project.root, since_ns=started)
            detail = t("{count} executed in {duration}s").format(count=result.executed, duration=result.duration_s)
        except (OSError, ValueError, TypeError, subprocess.SubprocessError) as exc:
            detail = str(exc)
            if settings.get("check.result_format", ("junit",))[0] == "json":
                fixes.append(t("Check the JSON converter in check.command"))
            else:
                fixes.append(t("Set check.junit to the report glob and configure pytest --junitxml, vitest --reporter=junit, "
                               "Surefire (default), gotestsum --junitfile or the cargo nextest JUnit profile"))
        if run.exit_code:
            detail += t(" (exit {code}, log {log})").format(code=run.exit_code, log=run.log_path)
            fixes.append(t("Fix check.fast and rerun uf doctor"))
        details.append(f"paths[{index}]: {detail}")
    return "fail" if fixes else "ok", ", ".join(details), ". ".join(dict.fromkeys(fixes))


def baseline(project, t):
    from ultra_flow import baseline as snapshot

    try:
        sha = snapshot.resolve(project.root)
    except (OSError, ValueError):  # like A4: no git history yet is a warning, not a broken project
        return "warn", t("No default branch commit to take the baseline from"), "git commit"
    try:
        data, hit = snapshot.snapshot(project, sha)
    except (OSError, ValueError) as exc:
        return "fail", t("Cannot take the baseline: {error}").format(error=exc), t("Fix git or check.full and run uf baseline")
    detail = t("{sha}: {known} known failures, {flaky} flaky").format(sha=sha[:12], known=len(data["known"]), flaky=len(data["flaky"]))
    return "ok", detail + (t(" (cached)") if hit else ""), ""


def tooling(project, t):
    root = project.root
    formatters, linters = [], []
    if (root / "ruff.toml").is_file() or "ruff" in config._read(root / "pyproject.toml").get("tool", {}):
        formatters.append("Ruff")
        linters.append("Ruff")
    if (root / "biome.json").is_file():
        formatters.append("Biome")
        linters.append("Biome")
    if (root / ".editorconfig").is_file() and any(
        "spotless" in p.read_text(encoding="utf-8").lower()
        for p in (root / "pom.xml", *root.glob("build.gradle*")) if p.is_file()
    ):
        formatters.append("Spotless")
    for tools, name, pattern in (
        (formatters, "Prettier", ".prettierrc*"), (formatters, "rustfmt", "rustfmt.toml"),
        (linters, "ESLint", ".eslintrc*"), (linters, "ESLint", "eslint.config.*"),
        (linters, "golangci-lint", ".golangci.*"),
    ):
        if name not in tools and any(p.is_file() for p in root.glob(pattern)):
            tools.append(name)
    detail = t("formatter: {formatter}, linter: {linter}").format(
        formatter=", ".join(formatters) or t("missing"), linter=", ".join(linters) or t("missing"))
    if formatters and linters:
        return "ok", detail, ""
    return "fail", detail, t("Configure both tools and rerun uf doctor")


def branch(project, t):
    try:
        current = approval_cli._git(project.root, "branch", "--show-current").strip()
        default = approval_cli._default_base(project.root).removeprefix("origin/")
    except (OSError, state.StateError):
        return "warn", t("Cannot determine the default branch"), "git branch -a"
    detail = t("default: {default}, HEAD: {head}, on default: {on_default}").format(
        default=default, head=current or t("detached"), on_default=t("yes") if current == default else t("no"))
    return "ok", detail, ""


def fresh_checkout(project, t):
    fix = t("Commit the corrected .ultra_flow/config.toml and rerun uf doctor")
    with tempfile.TemporaryDirectory() as tmp:
        try:
            approval_cli._git(project.root, "clone", "--local", "--no-hardlinks", str(project.root), tmp)
            approval_cli._git(Path(tmp), "rev-parse", "--verify", "HEAD")
        except (OSError, state.StateError) as exc:
            return "fail", t("Cannot clone HEAD: {error}").format(error=exc), t("Check git status and rerun uf doctor")

        # Use committed commands and files, but keep logs after the clone is removed.
        clone = Project(Path(tmp), project.state)
        data = config._read(clone.root / STATE / "config.toml")
        bootstrap = data.get("bootstrap")
        if not valid_command(bootstrap):
            return "fail", t("bootstrap missing or invalid in HEAD"), fix
        result = run_project_command(clone, "bootstrap", bootstrap, check_tree=False)  # bootstrap prepares the clone: new files are its job
        if result.exit_code:
            return "fail", t("bootstrap failed (exit {code}, log {log})").format(
                code=result.exit_code, log=result.log_path), fix

        paths = data.get("paths")
        if not isinstance(paths, list) or not paths:
            return "fail", t("No [[paths]] with check.fast in HEAD"), fix
        for index, entry in enumerate(paths):
            checks = entry.get("check") if isinstance(entry, dict) else None
            cmd = checks.get("fast") if isinstance(checks, dict) else None
            if not valid_command(cmd):
                return "fail", t("paths[{index}] check.fast missing or invalid in HEAD").format(index=index), fix
            result = run_project_command(clone, f"{index}-clone-fast", cmd)
            if result.exit_code:
                detail = t("paths[{index}] check.fast failed in fresh clone (log {log})").format(
                    index=index, log=result.log_path)
                local = run_project_command(project, f"{index}-local-fast", cmd)
                if local.exit_code:
                    detail += t(", also failed in working tree (log {log})").format(log=local.log_path)
                else:
                    files = approval_cli._git(project.root, "ls-files", "--others", "--exclude-standard")
                    detail += t(", passes in working tree. Likely untracked file dependency: {files}").format(
                        files=", ".join(files.splitlines()) or t("none found"))
                return "fail", detail, t("Fix check.fast in a fresh checkout and rerun uf doctor")
    return "ok", t("bootstrap and check.fast passed in a fresh clone"), ""


def _archunit(root: Path) -> bool:
    pom = root / "pom.xml"
    if pom.is_file():
        try:
            dependencies = ET.parse(pom).findall(".//{*}dependencies/{*}dependency")
        except ET.ParseError:
            dependencies = []
        for dep in dependencies:
            artifact = dep.findtext("{*}artifactId", "").strip()
            if dep.findtext("{*}scope", "").strip() == "test" and (artifact == "archunit" or artifact.startswith("archunit-")):
                return True
    for name in ("build.gradle", "build.gradle.kts"):
        path = root / name
        if path.is_file():
            gradle = re.sub(r"/\*.*?\*/|//[^\n]*", "", path.read_text(encoding="utf-8"), flags=re.DOTALL)
            if re.search(r"""\btest(?:Implementation|Compile|CompileOnly|RuntimeOnly)\s*\(?\s*['"]com\.tngtech\.archunit:archunit\b""", gradle):
                return True
    return False


def _boundaries(root: Path) -> bool:
    package = root / "package.json"
    if package.is_file():
        try:
            data = json.loads(package.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}
        eslint = data.get("eslintConfig") if isinstance(data, dict) else None
        plugins = eslint.get("plugins") if isinstance(eslint, dict) else None
        if isinstance(plugins, list) and ("boundaries" in plugins or "eslint-plugin-boundaries" in plugins):
            return True
    for path in (*root.glob(".eslintrc*"), *root.glob("eslint.config.*")):
        if path.is_file():
            text = re.sub(r"/\*.*?\*/|//[^\n]*|#[^\n]*", "", path.read_text(encoding="utf-8"), flags=re.DOTALL)
            if re.search(r"""['"]eslint-plugin-boundaries['"]|plugins['"]?\s*:\s*\[[^]]*['"]boundaries['"]""", text):
                return True
            if re.search(r"^\s*-\s*(?:eslint-plugin-)?boundaries\s*$", text, re.MULTILINE):
                return True
    return False


def architecture(project, t):
    root = project.root
    tools = []
    if (root / ".importlinter").is_file() or isinstance(config._read(root / "pyproject.toml").get("tool", {}).get("importlinter"), dict):
        tools.append("import-linter")
    if _archunit(root):
        tools.append("ArchUnit")
    if any(p.is_file() for p in root.glob(".dependency-cruiser.*")):
        tools.append("dependency-cruiser")
    if _boundaries(root):
        tools.append("eslint-plugin-boundaries")
    if tools:
        return "ok", ", ".join(tools), ""
    return "warn", t("No architecture linter detected"), t("Configure import-linter, ArchUnit, dependency-cruiser or eslint-plugin-boundaries")


CHECKS = {"A1": commands, "A2": baseline, "A3": tooling, "A4": branch, "A5": machine_results, "A6": fresh_checkout, "B11": linters, "T11": architecture}


def principle_rows(project, t) -> list[dict]:
    """One row per selected principle that has a readiness check."""
    rows = []
    selected = selection.read(project.state).get("principles", {})
    for principle in PRINCIPLES:
        pid = principle.id
        if pid not in CHECKS:
            continue
        if not isinstance(selected, dict) or not isinstance(selected.get(pid, {}), dict):
            raise config.ConfigError(t("Expected a principles table for {id}").format(id=pid))
        entry = selected.get(pid, {})
        mode = entry.get("mode", principle.default_mode)
        if not isinstance(mode, str) or mode not in selection.MODES or not isinstance(entry.get("enabled", True), bool):
            raise config.ConfigError(t("Invalid mode or enabled flag for {id}").format(id=pid))
        if not entry.get("enabled", pid != "B11") or mode == "off":
            if pid == "B11":  # B11 is opt-in: no row until it is enabled
                continue
            status, detail, fix = "skip", t("disabled"), ""
        else:
            status, detail, fix = CHECKS[pid](project, t)
            if status == "fail" and mode == "warn":
                status = "warn"
        rows.append({"id": "b11-linters" if pid == "B11" else pid, "status": status, "detail": detail, "fix": fix})
    return rows


def readiness(root: Path, as_json: bool, verify: bool = False, *, plan=False, dismiss=None) -> int:
    project = find(root) or Project(root.resolve(), root.resolve() / STATE)
    rows = []
    weakened = None
    t = str
    try:
        cfg = config.load(project.state)
        language = cfg.get("language.chat", ("en", None))[0]
        if isinstance(language, str):
            t = gettext.translation("ultra_flow", languages=[language], fallback=True).gettext
        if is_v1_installed(project):
            rows.append({"id": "v1", "status": "fail", "detail": t(V1_MESSAGE), "fix": ""})
        weakened = config.weakened(project.state, cfg, t)
        from ultra_flow import doctor_plan, providers
        from ultra_flow.stacks.local import doctor_rows

        rows += doctor_rows(project)
        checks = list(providers.doctor_rows(project, cfg))
        rows += checks
        if not plan:
            doctor_plan.refresh_providers(project, checks)
        rows += principle_rows(project, t)
        from ultra_flow.principles import enforcement

        rows.append(enforcement.check(project.root, t))
        from ultra_flow import lock

        if (project.state / "uf.lock").exists():
            rows.append(lock.row(project))
        if verify and not sources.offline(config._read(config.user_file())):
            rows.extend(lock.verify(project))
        rows += coexist.rows(project.root)
    except (OSError, ValueError) as exc:
        rows.append({"id": "config", "status": "fail", "detail": str(exc), "fix": t("Check configuration and rerun uf doctor")})
    try:
        settings = config._read(config.user_file())
        rows.extend(sources.check(project.state, settings))
    except (OSError, ValueError) as exc:
        rows.append({"id": "sources", "status": "fail", "detail": str(exc), "fix": "Check installation sources"})
    status, detail, fix = check_platform(project.root)
    rows.append({"id": "platform", "status": status, "detail": detail, "fix": fix})
    if plan:
        from ultra_flow import doctor_plan

        return doctor_plan.show(project, rows, dismiss, as_json, t, weakened)
    if as_json:
        print(json.dumps({"weakened": weakened, "checks": rows}))
    else:
        if weakened:
            print(weakened)
        print(t("id | status | detail | fix command"))
        for row in rows:
            print(" | ".join(row.values()))
    return int(any(row["status"] == "fail" for row in rows))
