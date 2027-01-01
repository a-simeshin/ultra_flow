"""Refresh setup steps in doctor. Next only reads the last snapshot."""

import hashlib
import json
import platform
import re
import shlex
import subprocess
import sys

from ultra_flow import context, doctor_platform, forge, knowledge_setup, packs, profile_cli, state
from ultra_flow.principles.registry import PRINCIPLES


def _path(project):
    key = hashlib.sha256(str(project.root.resolve()).encode()).hexdigest()
    return packs.cache().parent / "plan" / f"{key}.json"


def _saved(project):
    try:
        return state.read_json(_path(project))
    except (state.StateError, AttributeError):
        return {}


def open_steps(project):
    steps = _saved(project).get("open", [])
    return steps if isinstance(steps, list) and all(isinstance(s, str) for s in steps) else []


def _item(key, part, why, task, command, check="uf doctor --plan", *, admin=False, home=False):
    return {"id": key, "part": part, "why": why, "for_task": task, "command": command, "check_command": check,
            "needs_admin": admin, "can_run_in_home": home and not admin and part == "install"}


def _ci_job(root, gitlab):
    files = [root / ".gitlab-ci.yml"] if gitlab else (root / ".github/workflows").glob("*.y*ml")
    return any(path.is_file() and re.search(r"""(?m)^\s*(?:-\s*)?(?:run:\s*)?['"]?(?:uv run )?uf ci(?:\s|$|['"])""",
                                            path.read_text(encoding="utf-8")) for path in files)


def _tools(project, answers, t):
    system = answers.get("env.os", platform.system()).lower()
    windows = system.startswith("win")
    sources = answers.get("sources.kind", [])
    public = "public" in sources and "offline" not in sources

    def tool(name, why, task, command, check, *, admin=False, home=False):
        passed = doctor_platform._run(check, project.root) is not None
        if sources and not public and not passed:
            command = t("Provide {tool} from the approved source").format(tool=name)
            admin = True
        return _item(name, "ready" if passed else "install", why, task, command, subprocess.list2cmdline(check),
                     admin=admin and not passed, home=home and bool(sources))

    installer = ('powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"' if windows
                 else "curl -LsSf https://astral.sh/uv/install.sh | sh")
    yield tool("uv", t("uv installs and updates uf in your home directory"), t("setup"), installer, ["uv", "--version"], home=True)

    tasks = [answers.get("role", ""), *answers.get("tasks", [])]
    ui = next((task for task in tasks if re.search(r"\b(ui|ux|front[ -]?end|playwright|browser|e2e|designer|qa)\b", task, re.IGNORECASE)), None)
    if ui:
        # Probe the project's browser revisions without asking npx to fetch anything.
        probe = ("const p=require('playwright'); for(const b of [p.chromium,p.firefox,p.webkit])"
                 "require('fs').accessSync(b.executablePath())")
        yield tool("playwright", t("Playwright needs browsers to check the interface"), ui,
                   "npx playwright install", ["node", "-e", probe])

    kind = answers.get("repositories.forge")
    if not kind:
        try:
            kind = forge.kind(project)
        except (OSError, ValueError):
            kind = "none"  # doctor already reports invalid configuration
    kind = kind.lower()
    if kind in ("github", "gitlab"):
        cli = "gh" if kind == "github" else "glab"
        managers = answers.get("env.package_managers", [])
        brew = "brew" in managers or system in ("macos", "darwin") and not managers
        if windows:
            install = "winget install --id " + ("GitHub.cli" if cli == "gh" else "GLab.GLab")
        elif brew:
            install = f"brew install {cli}"
        else:
            install = f"{'dnf' if 'dnf' in managers else 'apt'} install {cli} (needs admin: ask IT)"  # uf never runs privileged
        yield tool(cli, t("uf uses the forge CLI to read CI results"), t("review changes"), install,
                   [cli, "--version"], admin=windows or not brew)

    ci = answers.get("tools.ci", "").lower()
    github_files = (project.root / ".github/workflows").is_dir()
    gitlab_file = (project.root / ".gitlab-ci.yml").is_file()
    if kind in ("github", "gitlab") or "gitlab" in ci or "github" in ci or github_files or gitlab_file:
        gitlab = "gitlab" in ci or ("github" not in ci and (kind == "gitlab" or gitlab_file and not github_files))
        path = ".gitlab-ci.yml" if gitlab else ".github/workflows/uf.yml"
        command = t("Type in chat: Add a job that runs `uf ci` in {path}").format(path=path)
        yield _item("ci", "ready" if _ci_job(project.root, gitlab) else "install",
                    t("CI checks each proposed change against its contract"), t("review changes"), command)


def _items(project, rows, answers, t):
    tasks = ", ".join(answers.get("tasks", [])) or t("project setup")
    names = {p.id: p.principle for p in PRINCIPLES}
    for row in rows:
        key, status, fix = row["id"], row["status"], row["fix"]
        if status == "skip" or (status != "ok" and not fix):
            continue
        part = {"ok": "ready", "fail": "install", "warn": "optional"}[status]
        why = t(names[key]) if key in names else row["detail"]
        if key in names and status != "ok":
            why += ": " + row["detail"]
        if key == "A1" and fix:
            editor = "notepad" if answers.get("env.os", platform.system()).lower().startswith("win") else "vi"
            fix = f"{editor} .ultra_flow/config.toml"
        if key == "enforcement" and "<runtime>" in fix:
            runtimes = answers.get("tools.runtimes", [])
            runtime = runtimes[0] if runtimes else t("my runtime")
            fix = t("Type in chat: Set up uf hooks for {runtime}").format(runtime=runtime)
            why = t("Hooks stop changes outside the approved scope")
        check = "uf doctor --plan --verify" if key.startswith("verify ") else "uf doctor --plan"
        yield _item(key, part, why, tasks, fix, check, admin="needs admin" in fix)
    yield from _tools(project, answers, t)
    for key, action in knowledge_setup.missing(project):
        yield _item(key, "install", t("A selected knowledge source is missing"), tasks, action, "uf knowledge detect")


def refresh_providers(project, rows):
    """Plain doctor refreshes just the provider steps in the last plan."""
    saved = _saved(project)
    steps = [step for step in open_steps(project) if not step.startswith("[provider:")]
    for row in rows:
        if row["fix"] and row["id"] not in saved.get("dismissed", []):
            steps.append(_action(_item(row["id"], "optional", row["detail"], "", row["fix"]), str))
    if steps != saved.get("open", []):
        state.write_json(_path(project), {**saved, "schema_version": state.SCHEMA_VERSION, "open": steps})


def _solution_items(root, descriptors):
    for d in descriptors:
        for step in d.get("readiness", []):
            args = shlex.split(step["check"])
            passed = args and doctor_platform._run(args, root) is not None
            part = "ready" if passed else "optional" if step.get("optional") else "install"
            item = _item(f"solutions.{d['id']}.{step['id']}", part, step["why"], d["name"],
                         step["command"], step["check"], admin=step.get("needs_admin", False))
            yield dict(item, solution=d["id"])


def _routes(project, answers):
    routes = {}
    if name := answers.get("tools.tracker"):
        routes[name] = "tracker"
    if names := answers.get("tools.knowledge"):
        providers = {m.id for m in context.providers(project.state)}
        for name in names:
            provider = "knowledge-" + name.casefold()
            routes[name] = provider if provider in providers else "knowledge-mcp"
    return routes


def _action(item, t):
    action = item["command"]
    if item["needs_admin"] and "needs admin" not in action:
        action = t("needs admin: ask IT") + " - " + action
    if item["id"].startswith("provider:"):
        action = f"{item['why']} - {action}"
    return f"[{item['id']}] {action}"


def _render(items, t, number=0):
    for part, title in (("ready", t("Ready")), ("install", t("Install or configure")), ("optional", t("Optional"))):
        print(title)
        group = [i for i in items if i["part"] == part]
        if part == "ready":
            print(", ".join(i["id"] for i in group) or t("None"))
            continue
        for item in group:
            number += 1
            print(f"{number}. {_action(item, t)}")
            print("   " + t("{why} (for {for_task})").format(**item))
            print("   " + t("Check: {check_command}").format(**item))
            if item["can_run_in_home"]:
                print("   " + t("Say yes to let me run this in your home directory."))
    return number


def _render_solutions(items, solutions, routes, t):
    labels = {"takes_over": t("uf takes over"), "stays": t("Stays with the solution"),
              "shared_artifacts": t("Shared artifacts"), "user_commands": t("Commands to keep using"),
              "configure_uf": t("Configure uf"), "configure_theirs": t("Configure the solution")}
    number = _render([i for i in items if "solution" not in i], t)
    for name, module in routes.items():
        print(f"{name}: {module}")
    for d in solutions:
        print(d["name"])
        for field, values in d["integration"].items():
            for value in values:
                print(f"  {labels[field]}: {value}")
        group = [i for i in items if i.get("solution") == d["id"]]
        if group:
            number = _render(group, t, number)


def show(project, rows, dismiss, as_json, t, weakened):
    try:
        answers = profile_cli.answers()
        descriptors = profile_cli.solutions(project.root, answers)
        solutions = [{"id": d["id"], "name": d["name"], "integration": d.get("integration", {})}
                     for d in descriptors if d.get("integration") or d.get("readiness")]
        routes = _routes(project, answers)
        items = list(_items(project, rows, answers, t))
        items.extend(_solution_items(project.root, descriptors))
        dismissed = set(_saved(project).get("dismissed", []))
        if dismiss is not None:
            if dismiss not in {i["id"] for i in items}:
                raise ValueError(t("Unknown plan item: {id}").format(id=dismiss))
            dismissed.add(dismiss)
        done = [i["id"] for i in items if i["part"] == "ready"]
        items = [i for i in items if i["id"] not in dismissed]
        items.sort(key=lambda i: ("ready", "install", "optional").index(i["part"]))
        steps = [_action(i, t) for i in items if i["part"] != "ready"]
        state.write_json(_path(project), {"schema_version": state.SCHEMA_VERSION, "done": done,
                                          "dismissed": sorted(dismissed), "open": steps})
    except (OSError, ValueError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    if as_json:
        print(json.dumps({"items": items, "weakened": weakened, "solutions": solutions, "routes": routes}, ensure_ascii=False))
    else:
        if weakened:
            print(weakened)
        _render_solutions(items, solutions, routes, t)
    return int(any(row["status"] == "fail" for row in rows))
