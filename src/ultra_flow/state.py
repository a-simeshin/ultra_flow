"""State files under .ultra_flow/: atomic, UTF-8, LF, versioned."""

import hashlib
import json
import os
import tempfile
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


def content_hash(paths: list[Path]) -> str:
    h = hashlib.sha256()
    for p in sorted(paths):
        h.update(p.name.encode() + b"\0")
        h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def runs_dir(state: Path) -> Path:
    return state / "runs"
