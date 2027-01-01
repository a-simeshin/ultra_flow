"""Resumable setup answers, separate from the discipline selected by config.profile."""

import argparse
import json
import platform
import shutil
import sys
from pathlib import Path
from urllib.parse import urlsplit

from ultra_flow import config, config_set, project, runtimes
from ultra_flow.lifecycle import _git

QUESTIONS = (
    "language.chat", "sources.kind", "role", "tasks",
    "repositories.paths", "repositories.forge", "repositories.layout", "repositories.roots",
    "tools.runtimes", "tools.frameworks", "tools.tracker", "tools.ci", "tools.tms",
    "tools.design", "tools.knowledge", "tools.warehouse", "tools.cloud",
    "env.os", "env.admin", "env.package_managers", "env.proxy", "env.corporate_ca", "env.network_limits",
    "team.mode", "team.approver", "team.process_owner", "team.codeowners",
    "update.mode", "network.context7", "network.update_check", "network.telemetry",
)
SOURCE_URLS = ("index", "tap", "mirror", "fork")
SETTINGS = {
    "language.chat", "sources.kind", *(f"sources.{name}" for name in SOURCE_URLS),
    "env.admin", "env.package_managers", "network.context7", "network.update_check",
    "network.telemetry", "update.mode", "shell",
}
LISTS = {
    "sources.kind", "tasks", "repositories.paths", "repositories.roots", "tools.runtimes",
    "tools.frameworks", "tools.design", "tools.knowledge", "env.package_managers",
}
CHOICES = {
    "sources.kind": ("public", *SOURCE_URLS, "offline"),
    "env.admin": ("yes", "no", "it"),
    "team.mode": ("alone", "team"),
    "update.mode": ("auto", "manual"),
    "shell": ("bash", "powershell"),
}
NETWORK = {
    "network.context7": "Send library documentation queries to Context7?",
    "network.update_check": "Request available uf versions from the configured download source?",
    "network.telemetry": "Allow future usage reporting? Telemetry is deferred and sends nothing today.",
}


def add(p: argparse.ArgumentParser) -> None:
    sub = p.add_subparsers(dest="action", required=True)
    show = sub.add_parser("show", help="setup answers, or with a name a discipline profile with the source of each value")
    show.add_argument("name", nargs="?")
    show.add_argument("--json", action="store_true")
    sub.add_parser("list", help="discipline profiles and where each is defined")
    sub.add_parser("for", help="the discipline profiles for a repository-relative file").add_argument("file")
    sub.add_parser("detect", help="find discipline profiles by path").add_argument("--json", action="store_true")
    edit = sub.add_parser("set")
    edit.add_argument("key", help="question key, language, or sources.index/tap/mirror/fork")
    edit.add_argument("value", help="text, true/false, or a JSON array for lists")
    sub.add_parser("next-question")
    sub.add_parser("team-proposal")


def _value(key: str, raw: str):
    if key not in QUESTIONS and key not in SETTINGS:
        raise ValueError(f"{key}: unknown setup key")
    if key in NETWORK:
        if raw not in ("true", "false"):
            raise ValueError(f"{key}: expected true or false")
        return raw == "true"
    values = json.loads(raw) if key in LISTS and raw.startswith("[") else [raw]
    if not isinstance(values, list) or not all(isinstance(v, str) and v.strip() for v in values):
        raise ValueError(f"{key}: expected nonempty strings")
    if key in CHOICES and (not values or any(v not in CHOICES[key] for v in values)):
        raise ValueError(f"{key}: choose from {', '.join(CHOICES[key])}")
    return values if key in LISTS else raw


def _detect(key: str, root: Path):
    if key == "env.os":
        return platform.system()
    if key == "env.package_managers":
        return [m for m in ("brew", "apt", "dnf", "winget", "scoop", "conda", "uv", "pip") if shutil.which(m)]
    if key == "tools.runtimes":
        return [name for name, d in runtimes.load_all().items() if shutil.which(d["version_command"][0])]
    if key == "shell":
        for exe in ("bash.exe", "pwsh.exe", "powershell.exe"):
            if shutil.which(exe):
                return "bash" if exe == "bash.exe" else "powershell"
    if key == "repositories.forge" and shutil.which("git"):
        url = _git(root, "config", "--local", "--get", "remote.origin.url", check=False).stdout.strip()
        if url:
            host = urlsplit(url).hostname if "://" in url else url.split(":")[0].split("@")[-1]
            return next((name for name in ("github", "gitlab") if name in (host or "").lower()), "other")
    return None


def _next(root: Path, answers: dict) -> dict:
    keys = QUESTIONS + (("shell",) if sys.platform == "win32" else ())
    for key in keys:
        if key in answers or (key.startswith("team.") and answers.get("team.mode") == "alone"):
            continue
        question = {"key": key, "action": "ask"}
        if key in CHOICES:
            question["choices"] = CHOICES[key]
        if key in LISTS:
            question["multiple"] = True
        if key in NETWORK:
            question["question"] = NETWORK[key]
        if key == "language.chat":
            question["default"] = "en"
        if key in ("sources.kind", "env.admin", "env.package_managers") and (p := project.find(root)):
            preset = config._read(p.state / "config.toml").get("preset", {})
            if not isinstance(preset, dict):
                raise config.ConfigError("preset: expected a table")
            names = SOURCE_URLS if key == "sources.kind" else (key.split(".")[1],)
            if hints := {name: preset[name] for name in names if name in preset}:
                question.update(action="confirm", preset=hints)
        if (detected := _detect(key, root)) is not None:
            question.update(action="confirm", detected=detected)
            if key == "shell":
                question["default"] = detected
        return question
    return {"action": "done"}


def answers() -> dict:
    user = config.user_file()
    data = config._read(user.with_name("profile.toml"))
    settings = config._read(user)
    settings.pop("modules", None)  # Setup also runs outside a project with its own modules.
    flat = config._flatten(settings, user, {})
    answers = {k: v for k, v in flat.items() if k in SETTINGS}
    for key in QUESTIONS:
        if key in SETTINGS:
            continue
        table, dot, field = key.partition(".")
        source = data.get(table, {}) if dot else data
        if not isinstance(source, dict):
            raise config.ConfigError(f"{table}: expected a table")
        if (field or key) in source:
            answers[key] = source[field or key]
    return answers


def _discipline(args: argparse.Namespace) -> int:
    from ultra_flow import profiles

    p = project.find(Path(args.project))
    state = p.state if p else None
    if args.action == "detect":
        from ultra_flow.init import detect

        root = Path(args.project).resolve()
        paths, _, _ = detect(p or project.Project(root, root / project.STATE))
        if args.json:
            print(json.dumps(paths, ensure_ascii=False))
        else:
            for path, names in paths.items():
                print(f"{path}\t{', '.join(names)}")
    elif args.action == "list":
        for name, path in profiles.names(state).items():
            print(f"{name}\t{path}")
    elif args.action == "for":
        print("\n".join(profiles.for_file(state, args.file)))
    else:
        data, sources = profiles.resolve(state, args.name)
        rows = {key: [value, sources[key]] for key, value in _flat(data).items()}
        if args.json:
            print(json.dumps(rows, ensure_ascii=False))
        for key, (value, source) in ({} if args.json else rows).items():
            print(f"{key} = {json.dumps(value, ensure_ascii=False)}\t{source}")
    return 0


def _flat(data: dict, prefix: str = "") -> dict:
    out = {}
    for key, value in data.items():
        out |= _flat(value, f"{prefix}{key}.") if isinstance(value, dict) and value else {f"{prefix}{key}": value}
    return out


def run(args: argparse.Namespace) -> int:
    if args.action in ("list", "for", "detect") or args.action == "show" and args.name:
        try:
            return _discipline(args)
        except (OSError, ValueError) as exc:
            print(f"uf: {exc}", file=sys.stderr)
            return 1
    user = config.user_file()
    profile = user.with_name("profile.toml")
    try:
        if args.action == "set":
            key = "language.chat" if args.key == "language" else args.key
            value = _value(key, args.value)
            path = user if key in SETTINGS else profile
            config_set._write(path, config_set._merge(config._read(path), config_set._nest(key, value)))
            return 0
        if args.action == "team-proposal":
            team = config._read(profile).get("team", {})
            if not isinstance(team, dict):
                raise config.ConfigError("team: expected a table")
            if team.get("mode") == "alone":
                team = {"mode": "alone"}
            print(config_set._toml({"team": team}), end="")
            return 0
        values = answers()
        if args.action == "next-question":
            print(json.dumps(_next(Path(args.project), values), ensure_ascii=False))
        else:
            values.setdefault("network.telemetry", False)
            if args.json:
                print(json.dumps(values, ensure_ascii=False))
            else:
                for key, value in values.items():
                    print(f"{key} = {json.dumps(value, ensure_ascii=False)}")
        return 0
    except (OSError, ValueError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
