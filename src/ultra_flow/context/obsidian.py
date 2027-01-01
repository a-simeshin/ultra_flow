"""Read local Obsidian vaults without resolving links or modifying notes."""

import hashlib
import re
from datetime import UTC, datetime
from pathlib import Path

from ultra_flow.context import page

FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
TAG = re.compile(r"(?<![\w/\\])#([\w-]+(?:/[\w-]+)*)")
LINK_OR_CODE = re.compile(r"\[\[.*?\]\]|(`+).*?\1")


def inline_tags(body: str):
    fence = None
    for line in body.splitlines():
        if fence:
            if fence.fullmatch(line):
                fence = None
        elif opening := FENCE.match(line):
            marker = opening[1]
            fence = re.compile(rf"\s*{marker[0]}{{{len(marker)},}}\s*")
        else:
            yield from TAG.findall(LINK_OR_CODE.sub(" ", line))


def provide(req: dict) -> dict:
    vaults = req.get("params", {}).get("vaults", [])
    if not isinstance(vaults, list) or not all(isinstance(v, str) and v.strip() for v in vaults):
        raise ValueError("vaults must be a list of non-empty paths")
    operation = req.get("operation", "search")
    requested = {tag.casefold() for tag in req.get("tags", [])}
    items, known, versions = [], set(), []
    for vault in vaults:
        root = Path(vault).expanduser()
        if not root.is_absolute() and req.get("state"):
            root = Path(req["state"]).parent / root
        if not root.is_dir():
            raise ValueError(f"vault directory unavailable: {root}")
        for path in sorted(root.rglob("*.md")):
            relative = path.relative_to(root)
            if path.is_symlink() or any(part.startswith(".") for part in relative.parts):
                continue
            if operation == "fetch" and str(path) != req.get("path"):
                continue
            stat = path.stat()
            version = str(stat.st_mtime_ns)
            if operation == "version":
                versions.append(f"{path}\t{version}")
                continue
            fields, body = page(path.read_text(encoding="utf-8-sig"))
            tags = {tag.removeprefix("#").casefold() for tag in fields.get("tags", [])}
            tags.update(tag.casefold() for tag in inline_tags(body) if not tag.isnumeric())
            known.update(tags)
            if operation != "fetch" and not (tags and tags <= requested):
                continue
            item = {
                "source": "obsidian", "path": str(path), "version": version,
                "timestamp": datetime.fromtimestamp(stat.st_mtime, UTC).isoformat(),
                "tags": sorted(tags), "topic": fields.get("topic") or relative.as_posix(),
                "enforce": fields.get("enforce", "").lower() == "true", "body": body,
            }
            if operation == "fetch":
                return {"item": item}
            items.append(item)
    if operation == "fetch":
        return {"item": None}
    if operation == "version":
        return {"version": hashlib.sha256("\n".join(versions).encode()).hexdigest()}
    return {"items": items, "vocab": sorted(known)}
