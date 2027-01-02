"""Resolve stack checks without installing packages or editing the team's build."""

import os
import re
import shlex
import shutil
import sys
import tempfile
import time
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path

from ultra_flow import config, junit, lock, sources, stacks
from ultra_flow.project import Project
from ultra_flow.run import run_project_command
from ultra_flow.stacks import detect


@dataclass(frozen=True)
class Provider:
    kind: str
    reason: str
    fix: str = ""
    command: str | list[str] | None = None


def _build(package, settings):
    powershell = sources.shell(settings)
    urls = [] if sources.offline(settings) else sources.indexes(settings)
    index = urls[0] if urls else ""
    flags = " --default-index " + sources.index_arg(index, powershell) if index else sources.WHEELS
    python = sources.quote(sys.executable, powershell)
    build = f"uv pip install --python {python} --no-binary {package} {package}{flags}"
    if sources.has_compiler():
        return Provider("sdist", f"{package} unavailable, C compiler found", build)
    return Provider("off", f"{package} unavailable, no C compiler",
                    sources.compiler_advice(settings, index, powershell) + "\n" + build)


def resolve(root: Path, spec: dict, settings: dict, *, project=False) -> Provider:
    fallback = None
    if package := spec.get("wheel"):
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", package):
            raise ValueError(f"invalid wheel name: {package!r}")
        try:
            import_module(lock.norm(package).replace("-", "_"))
            return Provider("wheel", f"{package} is importable")
        except (ImportError, OSError):
            fallback = _build(package, settings)
            if fallback.kind == "sdist" or not spec.get("command"):
                return fallback

    cmd = spec["command"]
    wrapper = spec.get("wrapper")
    missing = []
    if wrapper:
        path = root / wrapper
        if not path.is_file() or not os.access(path, os.X_OK):
            missing.append(spec.get("fix") or f"git restore -- {shlex.quote(wrapper)}")
        cmd = [str(path), *cmd]  # absolute: Windows resolves a relative argv[0] against the parent cwd
    else:
        tool = cmd[0] if isinstance(cmd, list) else shlex.split(cmd)[0]
        if not shutil.which(tool) and not (root / tool).is_file():
            missing.append(spec.get("fix") or f"Install {tool} and run uf doctor")
    if plugin := spec.get("plugin"):
        path = root / spec["config"]
        if not path.is_file() or plugin not in path.read_text(encoding="utf-8"):
            missing.append(f"Type in chat: Propose a separate change for approval in {spec['config']}: {spec['fragment']}")
    if missing:
        if fallback:
            missing.append(fallback.fix)
        return Provider("off", "missing tool or plugin", "\n".join(missing))
    reason = "project override" if project else "stack tool detected"
    if fallback:
        reason += f" ({fallback.reason})"
    return Provider("project" if project else "stack", f"{reason}: {cmd}", command=cmd)


def _settings(cfg):
    settings = {key: {} for key in ("env", "sources")}
    for key, (value, _) in cfg.items():
        section, _, field = key.partition(".")
        if section in settings:
            settings[section][field] = value
    if "shell" in cfg:
        settings["shell"] = cfg["shell"][0]
    return settings


def choices(p: Project, cfg: dict):
    catalog = detect.catalog_for(p.state)
    if not catalog:
        return
    settings = _settings(cfg)
    local = {name for name, entry in catalog.items() if entry.root.parent == p.state / "stacks"}
    for name in sorted(local):
        if cfg[f"stacks.{name}.mode"][0] == "off":
            del catalog[name]
            local.remove(name)
    roots = detect.detect(p, catalog)
    for path, entry in config.path_entries(p.state).items():
        if entry.get("stacks"):
            roots[path.as_posix()] = detect._layers(entry["stacks"], catalog)
    # A new project stack may have fixtures but no detection markers yet.
    for name in sorted(local.difference(*roots.values())):
        roots.setdefault(".", []).append(name)
    for path, names in roots.items():
        stack = detect.effective_stack(names, catalog)
        overrides = {key for name in names if name in local for key in stacks.load(catalog[name].root).get("providers", {})}
        checks = stack.get("providers", {})
        if package := stack.get("grammar", {}).get("package"):
            checks.setdefault("grammar", {"wheel": package})
        for check, spec in checks.items():
            key = f"{path}/{check}" if path != "." else check
            yield key, resolve(p.root / path, spec, settings, project=check in overrides)


def doctor_rows(p, cfg):
    for key, choice in choices(p, cfg):
        yield {"id": f"provider:{key}", "status": "warn" if choice.fix else "ok",
               "detail": f"{choice.kind}: {choice.reason}", "fix": choice.fix}


def run(p: Project, name: str, cmd, spec: dict, *, fixture=False):
    """Keep the original output even when a report is malformed."""
    started = time.time_ns()
    result = run_project_command(p, name, cmd, check_tree=not fixture)
    kind = spec.get("format")
    if result.rejected or kind not in ("junit", "json"):
        return result, None
    report = p.root / spec["report"] if "report" in spec else result.log_path
    try:
        if "report" in spec and report.stat().st_mtime_ns < started:
            raise ValueError(f"stale report: {report}")
        parsed = junit.parse(report) if kind == "junit" else junit.parse_json(report.read_text(encoding="utf-8"))
        if not parsed.executed:
            raise ValueError("no tests executed")
        return result, parsed
    except (OSError, ValueError, TypeError) as exc:
        return result._replace(rejected=True, detail=str(exc)), None


def fixture_problems(directory: Path, root: Path, checks: dict, *, project: bool):
    """Run each command once per fixture, with a clean copy for every provider."""
    if not checks:
        return
    settings = _settings(config.load(directory))
    for key, spec in checks.items():
        for kind in ("failing", "passing"):
            with tempfile.TemporaryDirectory() as tmp:
                folder = shutil.copytree(root / "fixtures" / kind, Path(tmp) / kind)
                p = Project(folder, directory)
                choice = resolve(folder, spec, settings, project=project)
                if choice.kind == "sdist" and not project:
                    # Only an explicitly trusted local pack may trigger a build. Keep it disposable.
                    package = spec["wheel"]
                    urls = [] if sources.offline(settings) else sources.indexes(settings)
                    flags = ["--default-index", urls[0]] if urls else ["--no-index", "--find-links", str(Path.cwd() / "wheels")]
                    cmd = ["uv", "pip", "install", "--target", tmp, "--no-binary", package, package, *flags]
                    build = run_project_command(p, f"build-{key}", cmd, check_tree=False)
                    if not build.exit_code:
                        break
                    if not spec.get("command"):
                        yield f"{key}: source build failed (exit {build.exit_code})"
                        break
                    spec = {k: v for k, v in spec.items() if k != "wheel"}
                    choice = resolve(folder, spec, settings)
                if choice.kind == "off":
                    yield f"{kind} {key}: {choice.fix}"
                    continue
                if not choice.command:
                    break
                result, parsed = run(p, f"{root.name}-{kind}-{key}", choice.command, spec, fixture=True)
                failed = bool(parsed.failed) if parsed else result.exit_code != 0
                if result.rejected or failed != (kind == "failing") or (not failed and result.exit_code):
                    yield f"{kind} {key}: exit {result.exit_code} {result.detail} (log {result.log_path})"
