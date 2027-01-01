"""State files under .ultra_flow/: atomic, UTF-8, LF, versioned."""

import hashlib
import json
import os
import tempfile
from collections.abc import Callable
from pathlib import Path

SCHEMA_VERSION = 1


class StateError(ValueError):
    pass


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False) + "\n")
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise StateError(f"{path}: {exc}") from exc
    version = data.get("schema_version")
    if version not in (SCHEMA_VERSION, SCHEMA_VERSION - 1) or not isinstance(version, int):
        raise StateError(f"{path}: schema_version {version!r} is not supported (this uf reads {SCHEMA_VERSION - 1} and {SCHEMA_VERSION})")
    return data


def content_hash(
    paths: list[Path], *, root: Path | None = None, normalize: Callable[[Path, bytes], bytes] | None = None
) -> str:
    h = hashlib.sha256()
    for p in sorted(paths):
        name = p.relative_to(root).as_posix() if root else p.name
        data = p.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")  # autocrlf never moves a hash
        h.update(name.encode() + b"\0")
        h.update(normalize(p, data) if normalize else data)
        if root:  # v1 directory hashes delimit each file's content as well as its path
            h.update(b"\0")
    return h.hexdigest()


def runs_dir(state: Path) -> Path:
    return state / "runs"


def ensure_runs_dir(runs: Path) -> None:
    runs.mkdir(parents=True, exist_ok=True)
    ignore = runs / ".gitignore"
    if not ignore.exists():
        ignore.write_text("*\n", encoding="utf-8", newline="\n")


def record_catch(state: Path, gate: str, event: str, count: int = 1) -> None:
    """Benchmark instrumentation must never change a gate's verdict."""
    if os.environ.get("UF_BENCH") != "1":
        return
    try:
        runs = runs_dir(state)
        ensure_runs_dir(runs)
        with (runs / "catches.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps({"gate": gate, "event": event, "count": count}) + "\n")
    except OSError:
        pass
