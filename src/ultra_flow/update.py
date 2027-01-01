"""Range-constrained updates. Only the detached worker queries sources during routine use."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import tomllib
import zipfile
from contextlib import contextmanager
from pathlib import Path

from ultra_flow import __version__, config, journal, packs, project, state
from ultra_flow.hooks import session as memory
from ultra_flow.hooks.event import Event, Verdict
from ultra_flow.update_sources import NUMBER, matches, offline, pypi, release_notes, releases, stage, tags, validate, version

DAY = 86400
ERRORS = (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError, zipfile.BadZipFile)


def period(value) -> int:
    m = re.fullmatch(r"([0-9]+)([smhdw]?)", str(value).strip())
    if not m or not int(m[1]):
        raise ValueError("expected a positive duration such as 30m, 24h or 7d")
    return int(m[1]) * {"": 1, "s": 1, "m": 60, "h": 3600, "d": DAY, "w": 7 * DAY}[m[2]]


def settings(directory: Path) -> dict:
    cfg = {k: v for k, (v, _) in config.load(directory).items()}
    spec = cfg.get("uf_version")
    if not spec:
        raise ValueError("set uf_version in .ultra_flow/config.toml before updating")
    matches(__version__, spec)
    source = str(cfg.get("update.source", "pypi"))
    if source != "pypi" and not source.startswith(("https://", "http://", "git+https://")):
        source = str((directory.parent / Path(source).expanduser()).resolve())
    return cfg | {"update.source": source}


def cache_path(directory: Path) -> Path:
    root = packs.cache().parent
    try:
        root.mkdir(parents=True, exist_ok=True)
        if not os.access(root, os.W_OK):
            raise PermissionError
    except OSError:
        root = state.runs_dir(directory)
        state.ensure_runs_dir(root)
    return root / "update-check.json"


@contextmanager
def lock(path: Path):
    """Serialize workers and switches without making hooks wait for a download."""
    with path.with_suffix(".lock").open("a+b") as f:
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def read(path: Path, cfg: dict) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    key = {"source": cfg["update.source"], "uf_version": cfg["uf_version"]}
    if any(data.get(k) != v for k, v in key.items()):
        return key | {"downloaded": data.get("downloaded", 0)}
    return data


def install(wheel: Path) -> None:
    """Adapters live in the distribution and are replaced together with the CLI."""
    prefix = Path(sys.prefix)
    if (prefix / "uv-receipt.toml").exists():
        cmd = ["uv", "tool", "install", "--offline", "--force"]
    elif (prefix / "pipx_metadata.json").exists():
        cmd = ["pipx", "runpip", prefix.name, "install", "--no-index", "--no-deps"]
    else:
        cmd = [sys.executable, "-m", "pip", "install", "--no-index", "--no-deps"]
    subprocess.run([*cmd, str(wheel)], check=True, stdout=sys.stderr)


def task_boundary(directory: Path) -> dict | None:
    """An unfinished step suppresses reminders. A completed step starts a new opportunity."""
    boundary = {}
    for path in (directory / "changes").glob("*/journal.jsonl"):
        running = set()
        completed = 0
        for row in journal.read(directory, path.parent.name):
            if row["event"] == "task_start":
                running.add(row.get("task"))
            elif row["event"] == "task_result":
                running.discard(row.get("task"))
                completed += 1
            elif row["event"] in ("done", "cancelled", "parked"):
                running.clear()
        if running:
            return None
        boundary[path.parent.name] = completed
    return boundary


def busy(directory: Path) -> bool:
    return task_boundary(directory) is None


def pack_sources(pack: packs.Pack):
    if (offline() or not re.fullmatch(NUMBER, pack.version.removeprefix("v"))) and (pack.source.startswith("git+") or "==" in pack.source):
        return
    if pack.source.startswith("git+https://"):
        available = tags(pack.source)
    elif "==" in pack.source:
        available = {v: f"{pack.name}=={v}" for v, files in pypi(pack.name).items()
                     if re.fullmatch(NUMBER, v) and any(not f.get("yanked") for f in files)}
    else:
        yield pack.source
        return
    for v in sorted(available, key=version, reverse=True):
        if version(v) > version(pack.version.removeprefix("v")):
            yield available[v]


def compatible(pack: packs.Pack, target: str) -> bool:
    manifest = pack.root / "pack.toml"
    data = tomllib.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    return "requires_uf" not in data or matches(target, data["requires_uf"])


def compatible_packs(directory: Path, target: str) -> dict:
    changes = {}
    for old in packs.installed(directory).values():
        for source in pack_sources(old):
            candidate = packs.install(source)
            if candidate.name != old.name:
                raise ValueError(f"pack name changed: {old.name}")
            if candidate == old:
                break
            if compatible(candidate, target):
                changes[old.name] = {"previous": old.sha256, "pack": vars(candidate)}
                break
        if old.name not in changes and not compatible(old, target):
            raise ValueError(f"{old.name} is incompatible with uf {target}")
    return changes


def apply(directory: Path, wheel: Path | None, target: str, changes: dict, manual: bool) -> str:
    if not matches(target, settings(directory)["uf_version"]):
        raise ValueError(f"{target} is outside the current uf_version")
    if busy(directory):
        raise ValueError("a task is running, retry after it finishes")
    locked = packs.read_lock(directory)
    for name, entry in changes.items():
        if locked[name].sha256 != entry["previous"]:
            raise ValueError(f"{name} changed since download")
        pack = packs.Pack(**entry["pack"])
        pack.verify()
        locked[name] = pack
    summary = f"uf {__version__} -> {target}" if wheel else f"uf {target} is current"
    if wheel:
        notes = validate(wheel, target)
        summary += "\n" + (notes if manual else notes[:500])
        if manual:
            print(summary, flush=True)
        install(wheel)
    if changes:
        packs.write_lock(directory, locked)
        summary += "\nUpdated packs: " + ", ".join(changes)
    return summary


def clear_pending(data: dict) -> None:
    for key in ("pending", "packs", "project", "wheel", "sha256"):
        data.pop(key, None)


def automatic(cfg: dict) -> bool:
    return cfg.get("update.mode") in ("auto", "automatic")


def refresh(directory: Path, cfg: dict, path: Path, data: dict) -> None:
    now = time.time()
    data["time"] = now  # even a timeout waits for the next interval
    state.write_json(path, data)
    available = releases(cfg["update.source"])
    allowed = [v for v in available if matches(v, cfg["uf_version"])]
    latest = max(allowed, key=version, default=None)
    if not automatic(cfg):
        newest = max(available, key=version, default=None)
        if newest and version(newest)[0] > version(__version__)[0] and (not latest or version(latest) <= version(__version__)):
            latest = newest
        notes = {}
        for v in available:
            if latest and version(__version__) < version(v) <= version(latest):
                try:
                    notes[v] = data.get("notes", {}).get(v) or release_notes(available[v], v)
                except ERRORS:
                    continue  # missing notes must not hide an available release
        data["notes"] = notes
    if not latest:
        data.pop("latest", None)
        state.write_json(path, data)
        return
    data["latest"] = latest
    state.write_json(path, data)
    if (not automatic(cfg) or now - data.get("downloaded", 0) < DAY or latest == data.get("skip")
            or version(latest) < version(__version__) or data.get("pending")):
        return
    data["downloaded"] = now
    state.write_json(path, data)
    changes = compatible_packs(directory, latest)
    if version(latest) > version(__version__):
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            wheel = stage(available[latest], Path(tmp))
            validate(wheel, latest)
            data["wheel"] = wheel.name
            data["sha256"] = hashlib.sha256(wheel.read_bytes()).hexdigest()
            wheel.replace(path.parent / wheel.name)
    elif not changes:
        return
    data.update(pending=latest, packs=changes, project=str(directory))
    state.write_json(path, data)


def disabled() -> bool:
    return offline() or any(os.getenv(k) for k in ("CI", "CLAUDE_CODE_REMOTE", "CODESPACES", "REMOTE_CONTAINERS"))


def check(start: Path, *, session=False, worker=False, event: Event | None = None) -> Verdict | None:
    if disabled():
        return None
    try:
        p = project.find(start)
        if not p:
            return None
        cfg = settings(p.state)
        if cfg.get("update.check", True) in (False, "off") or cfg.get("update.mode") == "off":
            return None
        path = cache_path(p.state)
        with lock(path):
            return cached_check(p, cfg, path, session, worker, event)
    except ERRORS:
        return None  # a failed check must never interfere with a hook or command


def cached_check(p: project.Project, cfg: dict, path: Path, session: bool, worker: bool, event: Event | None) -> Verdict | None:
    data = read(path, cfg)
    now = time.time()
    if now < data.get("snooze_until", 0):
        return None
    target = data.get("pending")
    if (session and automatic(cfg) and target and data.get("project") == str(p.state)
            and target != data.get("skip") and matches(target, cfg["uf_version"]) and version(target) >= version(__version__)):
        wheel = None
        if version(target) > version(__version__):
            wheel = path.parent / Path(data["wheel"]).name
            if hashlib.sha256(wheel.read_bytes()).hexdigest() != data["sha256"]:
                raise ValueError("staged wheel changed")
        summary = apply(p.state, wheel, target, data["packs"], False)
        clear_pending(data)
        state.write_json(path, data)
        if wheel:
            wheel.unlink(missing_ok=True)
        from ultra_flow import health

        report = health.read(p.state)
        report.setdefault("lines", []).append(summary)
        state.write_json(state.runs_dir(p.state) / health.FILE, report)
        return Verdict("context", context=summary)
    if (not event or session) and now - data.get("time", 0) >= period(cfg.get("update.check_interval", "24h")):
        if worker:
            refresh(p.state, cfg, path, data)
        else:
            flags = {"creationflags": subprocess.DETACHED_PROCESS} if os.name == "nt" else {"start_new_session": True}
            subprocess.Popen([sys.executable, "-I", "-m", "ultra_flow.update", str(p.root)],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **flags)
    if event and not automatic(cfg) and (boundary := task_boundary(p.state)) is not None:
        key = [str(p.root), boundary, data.get("snooze_until"), memory.mismatch(p.state, event.runtime).exists()]
        if event.kind == "prompt" and event.session_id:
            if memory.read(event.session_id).get("update_task") == key:
                return None
            memory.remember(event.session_id, update_task=key)
        latest = data.get("latest")
        if latest and latest != data.get("skip") and version(latest) > version(__version__) and (
            matches(latest, cfg["uf_version"]) or version(latest)[0] > version(__version__)[0]
        ):
            from ultra_flow.update_prompt import prompt

            return prompt(p, event, data, latest)
    return None


def hook(event: Event) -> Verdict | None:
    if event.agent == "sub" or event.source == "compact" or (event.kind == "prompt" and not (event.prompt or "").strip()):
        return None
    return check(Path(event.cwd), session=event.kind == "session_start", event=event)


def add(p: argparse.ArgumentParser) -> None:
    group = p.add_mutually_exclusive_group()
    group.add_argument("--to", metavar="VERSION", help="install an exact version inside uf_version")
    group.add_argument("--snooze", metavar="PERIOD", help="pause checks, e.g. 1h or 7d")
    group.add_argument("--skip", metavar="VERSION", help="skip reminders for this release")


def run(args: argparse.Namespace) -> int:
    try:
        p = project.find(Path(args.project))
        if not p:
            raise ValueError("no .ultra_flow project found")
        cfg = settings(p.state)
        path = cache_path(p.state)
        with lock(path):
            return manual(args, p, cfg, path)
    except ERRORS as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1


def manual(args: argparse.Namespace, p: project.Project, cfg: dict, path: Path) -> int:
    data = read(path, cfg)
    if args.snooze is not None or args.skip is not None:
        if args.skip is not None:
            version(args.skip)
            data["skip"] = args.skip
            if data.get("pending") == args.skip:
                clear_pending(data)
        else:
            data["snooze_until"] = time.time() + period(args.snooze)
        state.write_json(path, data)
        return 0
    spec = cfg["uf_version"]
    if args.to is not None and not matches(args.to, spec):
        raise ValueError(f"{args.to} is outside uf_version {spec}")
    source = cfg["update.source"]
    if offline() and not Path(source).exists():
        raise ValueError("offline mode requires a local source")
    available = releases(source)
    targets = [v for v in available if matches(v, spec) and (not args.to or version(v) == version(args.to))]
    if not targets:
        raise ValueError(f"no matching release for {args.to or spec} at {source}")
    target = max(targets, key=version)
    with tempfile.TemporaryDirectory() as tmp:
        wheel = stage(available[target], Path(tmp)) if version(target) != version(__version__) else None
        changes = compatible_packs(p.state, target)
        summary = apply(p.state, wheel, target, changes, True)
        if not wheel or changes:
            print(summary.splitlines()[-1])
    clear_pending(data)
    state.write_json(path, data)
    return 0


if __name__ == "__main__":
    check(Path(sys.argv[1]), worker=True)
