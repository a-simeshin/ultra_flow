"""Select whole OKF pages from local knowledge bases."""

import argparse
import hashlib
import json
import re
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from ultra_flow import config, modules, packs, project, state
from ultra_flow.context import project_docs
from ultra_flow.contract.openspec import check_name
from ultra_flow.modules import protocol

BUNDLE = Path(__file__).resolve().parents[1] / "bundle/knowledge"


def scalar(value: str) -> str:
    return value.strip().strip("'\"")


def page(text: str) -> tuple[dict, str]:
    """Read flat OKF fields and inline or block tags, ignoring other producer metadata."""
    match = re.match(r"---[ \t]*\n(.*?)^---[ \t]*(?:\n|$)", text, re.MULTILINE | re.DOTALL)
    if not match:
        return {}, text
    fields = {}
    key = None
    for line in match[1].splitlines():
        line = re.sub(r"\s+#.*$", "", line).rstrip()
        if not line or line.startswith("#"):
            continue
        if key == "tags" and line.lstrip().startswith("- "):
            fields[key].append(scalar(line.lstrip()[2:]))
        elif not line[0].isspace():
            key, _, value = line.partition(":")
            if key == "tags":
                fields[key] = [scalar(v) for v in value.strip().strip("[]").split(",") if v.strip()]
            elif key in ("topic", "enforce", "version", "timestamp"):
                fields[key] = scalar(value)
    return fields, text[match.end():]


BUILTIN = {"knowledge-project": "project", "knowledge-user": "user", "knowledge-obsidian": "obsidian", "knowledge-bundle": "bundle"}


def roots(layer: str, directory: Path | None) -> list[Path]:
    if layer == "project":
        return [directory / "knowledge"] if directory else []
    if layer == "user":
        return [user] if (user := config.user_okf_path()) else []
    installed = sorted(packs.installed(directory).values(), key=lambda p: p.name) if directory else []
    return [BUNDLE, *(pack.root / "knowledge" for pack in installed)]


def dictionary(body: str):
    aliases = False
    for line in body.splitlines():
        if line.startswith("#") or line.strip().lower() == "aliases:":
            aliases = line.strip("# :").lower() == "aliases"
        elif not aliases and (entry := re.fullmatch(r"-\s+([^\s:]+):\s+\S.*", line)):
            yield entry[1]


def provide(layer: str, req: dict) -> dict:
    """A built-in provider: operations search (by tags), fetch (one page by path) and version (of the layer)."""
    if layer == "obsidian":
        from ultra_flow.context import obsidian

        return obsidian.provide(req)
    directory = Path(req["state"]) if req.get("state") else None
    operation, requested = req.get("operation", "search"), set(req.get("tags", []))
    items, known, versions = [], set(), []
    for root in roots(layer, directory):
        docs = project_docs.registered(directory) if layer == "project" else {}
        for path in sorted(root.rglob("*.md")) + sorted(docs):
            if path not in docs and (path.name == "index.md" or path.is_symlink()
                                     or any(part.startswith(".") for part in path.relative_to(root).parts)):
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                if path in docs:  # Recursive patterns can also match binary attachments.
                    continue
                raise
            fields, body = page(text)
            if path == root / "tags.md":
                known.update(dictionary(body))
                continue
            tags = set(fields.get("tags", []))
            if path in docs:
                fields["topic"] = docs[path].as_posix()
                if kind := project_docs.kind(docs[path]):
                    tags.add(kind)
            known.update(tags)
            version = fields.get("version") or fields.get("timestamp") or hashlib.sha256(text.encode()).hexdigest()
            versions.append(f"{path}\t{version}")
            item = {
                "source": layer, "path": str(path), "version": version, "timestamp": fields.get("timestamp"),
                "tags": sorted(tags), "topic": fields.get("topic") or ",".join(sorted(tags)),
                "enforce": fields.get("enforce", "").lower() == "true", "body": body, "explicit_topic": "topic" in fields,
            }
            if operation == "fetch" and str(path) == req.get("path"):
                return {"item": {k: v for k, v in item.items() if k != "explicit_topic"}}
            if tags and tags <= requested:
                items.append(item)
    if operation == "fetch":
        return {"item": None}
    if operation == "version":
        return {"version": hashlib.sha256("\n".join(versions).encode()).hexdigest()}
    return {"items": items, "vocab": sorted(known)}


def stale(item: dict, days) -> bool:
    if not isinstance(days, (int, float)) or isinstance(days, bool) or not item.get("timestamp"):
        return False
    try:
        when = datetime.fromisoformat(str(item["timestamp"]))
    except ValueError:
        return False
    when = when if when.tzinfo else when.replace(tzinfo=UTC)
    return datetime.now(UTC) - when > timedelta(days=days)


def providers(directory: Path | None) -> list[modules.Manifest]:
    found = [m for m in modules.discover(directory).values() if m.kind == "provider"]
    order = list(BUILTIN)
    return sorted(found, key=lambda m: (order.index(m.id) if m.id in BUILTIN else len(order), m.id))


def select(directory: Path | None, requested: set[str], vocab: bool = False) -> tuple[list, list[tuple[str, str]]]:
    """Ask every provider in order (project, user, bundle, then custom ones); returns the result and (mode, line)
    for each unavailable provider, which fails open with no items."""
    cfg = config.load(directory)
    items, known, unavailable, topics = [], set(), [], {}
    for m in providers(directory):
        mode = config.mode(cfg, m.id)
        if mode == "off":
            continue
        prefix = f"modules.{m.id}.params."
        params = {**m.params, **{k.removeprefix(prefix): v for k, (v, _) in cfg.items() if k.startswith(prefix)}}
        req = {"schema_version": protocol.SCHEMA_VERSION, "module": m.id, "operation": "search", "tags": sorted(requested),
               "state": str(directory) if directory else None, "params": params, "mode": mode}
        own = m.id in BUILTIN and m.path.is_relative_to(modules.builtin_dir())
        try:
            if m.pack:
                raise protocol.CallError("executable pack code stays off until uf trust exists")
            out = provide(BUILTIN[m.id], req) if own else protocol.call(m, req, Path.cwd(), params.get("timeout"), strict=True)
            got = out.get("items", [])
            if not isinstance(got, list) or not all(isinstance(i, dict) and isinstance(i.get("body"), str) for i in got):
                raise protocol.CallError("items: expected a list of pages with a body")
        except (protocol.CallError, OSError, ValueError) as exc:
            unavailable.append((mode, f"provider {m.id} unavailable: {exc}"))
            continue
        for item in got:
            topic = item.pop("explicit_topic", True) and item.get("topic")
            # A page with its own topic hides the same topic from farther providers; tag-only pages all stay.
            if topic and topics.setdefault(topic, m.id) != m.id:
                continue
            items.append({**item, "source": item["source"] if own else m.id, "stale": stale(item, params.get("freshness_days"))})
        known.update(v for v in out.get("vocab", []) if isinstance(v, str))
    return (sorted(known) if vocab else items), unavailable


def task_tags(directory: Path | None, ref: str) -> set[str]:
    change, _, task_id = ref.partition("/")
    check_name(change)
    if not task_id or "/" in task_id:
        raise ValueError("expected --task <change>/<task>")
    if not directory:
        raise ValueError("--task requires a uf project")
    contract = state.read_json(directory / "changes" / change / "contract.json")
    for task in contract.get("tasks", []):
        if task["id"] == task_id:
            tags = task.get("tags", [])
            if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
                raise ValueError(f"{ref}: expected a list of tags")
            return set(tags)
    raise ValueError(f"unknown task: {ref}")


def add(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--tags", metavar="a,b", help="add comma-separated tags to the selection")
    parser.add_argument("--task", metavar="CHANGE/TASK", help="read tags from a contract task")
    parser.add_argument("--vocab", action="store_true", help="list known tags")
    parser.add_argument("--json", action="store_true")


def run(args: argparse.Namespace) -> int:
    if not (args.tags or args.task or args.vocab):
        print("uf: expected --tags, --task or --vocab", file=sys.stderr)
        return 2
    try:
        p = project.find(Path(args.project), shared=True)
        directory = p.state if p else None
        tags = {t.strip() for t in (args.tags or "").split(",") if t.strip()}
        if args.task:
            tags.update(task_tags(directory, args.task))
        result, unavailable = select(directory, tags, args.vocab)
    except (OSError, ValueError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    for _, line in unavailable:
        print(f"uf: {line}", file=sys.stderr)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    elif args.vocab:
        print("\n".join(result))
    else:
        for item in result:
            print(f"[{item['source']}] {item['path']} ({item['version']}{', stale' if item['stale'] else ''})\n{item['body']}")
    return int(any(mode == "block" for mode, _ in unavailable))
