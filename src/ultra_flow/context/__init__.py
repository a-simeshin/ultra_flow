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


def wiki_installed(root: Path) -> bool:
    """Recognize the plugin registry, a configured user base or a standalone skill."""
    from ultra_flow import coexist, install, runtimes

    if "okf-wiki" in coexist._plugins() or config.user_okf_path():
        return True
    skills = [Path.home() / ".agents/skills", root / ".agents/skills"]
    for runtime in runtimes.load_all().values():
        skills.extend(install.destination(runtime, root, local) / "skills" for local in (True, False))
    return any((directory / name / "SKILL.md").is_file() for directory in skills
               for name in ("okf-wiki", "okf-wiki/read", "okf-wiki/write", "okf-wiki-read", "okf-wiki-write"))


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
            elif key in ("topic", "restricts", "kind", "enforce", "version", "timestamp"):
                fields[key] = scalar(value)
    return fields, text[match.end():]


BUILTIN = {f"knowledge-{layer}": layer for layer in ("project", "user", "context7", "obsidian", "bundle", "command", "mcp")}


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
    if layer == "context7":
        from ultra_flow.context import context7

        return context7.provide(req)
    if layer == "obsidian":
        from ultra_flow.context import obsidian

        return obsidian.provide(req)
    if layer in ("command", "mcp"):
        from ultra_flow.context.external import provide_external

        return provide_external(layer, req)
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
                "enforce": fields.get("enforce", "").lower() == "true", "body": body,
                **{k: fields[k] for k in ("kind", "restricts") if k in fields},
            }
            if operation == "fetch" and str(path) == req.get("path"):
                return {"item": item}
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


PRIORITY = {"project": 0, "user": 1, "context7": 2, "knowledge-context7": 2, "provider-context7": 2, "bundle": 4}


def render(item: dict) -> str:
    suffix = ", stale" if item["stale"] else ""
    return f"[{item['source']}] {item['path']} ({item['version']}{suffix})\n{item['body']}\n"


def enforced(item: dict) -> bool:
    """An internal or corporate page marked enforce: true; project, user, Context7 and bundle pages cannot enforce."""
    return PRIORITY.get(item["source"], 3) == 3 and item.get("enforce") is True


def report(items: list[dict], requested: set[str], budget: int | None, exceptions: frozenset[str] = frozenset()) -> dict:
    """Resolve topics before budgeting so an oversized winner cannot revive a lower rule.

    An enforced page outranks every other source; a project page wins over it only on a topic the change lists in
    knowledge_exceptions, which the human approved.
    """
    def rank(item):
        level = PRIORITY.get(item["source"], 3)
        if enforced(item):
            level = 0.5 if item["topic"] in exceptions else -1
        return level, -len(requested.intersection(item.get("tags", [])))

    api_topics = {i["topic"] for i in items if i.get("kind") == "api" and PRIORITY.get(i["source"]) == 2}
    winners, overrides = {}, {}
    selected, overflow = [], []
    remaining = None if budget is None else budget * 4
    for item in sorted(items, key=rank):
        source, topic = item["source"], item["topic"]
        restriction = source in ("project", "user") and item.get("restricts") == topic and topic in api_topics
        if topic and not restriction:
            winner = winners.setdefault(topic, item)
            if winner["source"] != source:
                label = f"{winner['source']} (enforced)" if enforced(winner) else winner["source"]
                overrides[f"{label} overrides {source} on {topic}"] = None
                continue
        if remaining is not None:
            size = len(render(item))
            if size > remaining:
                overflow.append({k: item[k] for k in ("source", "path", "version", "topic")})
                continue
            remaining -= size
        selected.append(item)
    return {"items": selected, "overrides": list(overrides), "overflow": overflow}


def valid_page(item: object) -> bool:
    return (isinstance(item, dict)
            and all(isinstance(item.get(k), str) for k in ("body", "path", "version"))
            and isinstance(item.get("tags", []), list)
            and all(isinstance(tag, str) for tag in item.get("tags", []))
            and (item.get("topic") is None or isinstance(item["topic"], str)))


def select(directory: Path | None, requested: set[str], vocab: bool = False,
           budget: int | None = None, exceptions: frozenset[str] = frozenset(),
           root: Path | None = None) -> tuple[list | dict, list[tuple[str, str]]]:
    """Collect provider results and report unavailable providers separately."""
    cfg = config.load(directory)
    items, known, unavailable = [], set(), []
    for m in providers(directory):
        mode = config.mode(cfg, m.id)
        if mode == "off" or (vocab and m.id == "knowledge-context7"):
            continue
        prefix = f"modules.{m.id}.params."
        params = {**m.params, **{k.removeprefix(prefix): v for k, (v, _) in cfg.items() if k.startswith(prefix)}}
        req = {"schema_version": protocol.SCHEMA_VERSION, "module": m.id, "operation": "search", "tags": sorted(requested),
               "state": str(directory) if directory else None, "params": params, "mode": mode}
        if m.id == "knowledge-context7" and root:
            req["project"] = str(root)
        own = m.id in BUILTIN and m.path.is_relative_to(modules.builtin_dir())
        try:
            if m.pack:
                raise protocol.CallError("executable pack code stays off until uf trust exists")
            out = provide(BUILTIN[m.id], req) if own else protocol.call(m, req, Path.cwd(), params.get("timeout"), strict=True)
            got = out.get("items", [])
            if not isinstance(got, list) or not all(valid_page(i) for i in got):
                raise protocol.CallError("items: expected a list of pages with body, path, version and valid topic metadata")
        except (protocol.CallError, OSError, ValueError) as exc:
            unavailable.append(("warn" if own and m.fail == "open" else mode, f"provider {m.id} unavailable: {exc}"))
            continue
        for item in got:
            topic = item.get("topic") or ",".join(sorted(set(item.get("tags", []))))
            items.append({**item, "topic": topic, "source": item["source"] if own else m.id,
                          "stale": stale(item, params.get("freshness_days"))})
        known.update(v for v in out.get("vocab", []) if isinstance(v, str))
    return (sorted(known) if vocab else report(items, requested, budget, exceptions)), unavailable


def task_tags(directory: Path | None, ref: str) -> tuple[set[str], frozenset[str]]:
    """The task's tags and its change's approved knowledge exceptions."""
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
            return set(tags), frozenset(contract.get("knowledge_exceptions", []))
    raise ValueError(f"unknown task: {ref}")


def add(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--wiki-status", action="store_true", help="check for okf-wiki without querying providers")
    parser.add_argument("--tags", metavar="a,b", help="add comma-separated tags to the selection")
    parser.add_argument("--task", metavar="CHANGE/TASK", help="read tags from a contract task")
    parser.add_argument("--vocab", action="store_true", help="list known tags")
    parser.add_argument("--budget", type=int, metavar="TOKENS", help="limit builder text to roughly four characters per token")
    parser.add_argument("--json", action="store_true")


def run(args: argparse.Namespace) -> int:
    if args.budget is not None and args.budget < 0:
        print("uf: --budget must be nonnegative", file=sys.stderr)
        return 2
    if not (args.tags or args.task or args.vocab or args.wiki_status):
        print("uf: expected --tags, --task or --vocab", file=sys.stderr)
        return 2
    try:
        p = project.find(Path(args.project), shared=True)
        if args.wiki_status:
            installed = wiki_installed(p.root if p else Path(args.project))
            print(json.dumps({"installed": installed}) if args.json else
                  "okf-wiki available" if installed else "okf-wiki absent: skipped wiki research and lesson recording.")
            return 0
        directory = p.state if p else None
        tags = {t.strip() for t in (args.tags or "").split(",") if t.strip()}
        exceptions = frozenset()
        if args.task:
            more, exceptions = task_tags(directory, args.task)
            tags.update(more)
        result, unavailable = select(directory, tags, args.vocab, args.budget, exceptions, p.root if p else None)
    except (OSError, ValueError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    for _, line in unavailable:
        print(f"uf: {line}", file=sys.stderr)
    if not args.vocab:
        result["unavailable"] = [line for _, line in unavailable]
        result["stale"] = [{k: item[k] for k in ("source", "path")} for item in result["items"] if item["stale"]]
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    elif args.vocab:
        print("\n".join(result))
    else:
        for item in result["items"]:
            print(render(item), end="")
        for line in result["overrides"]:
            print(f"uf: {line}", file=sys.stderr)
        for item in result["stale"]:
            print(f"uf: stale: [{item['source']}] {item['path']}", file=sys.stderr)
        for item in result["overflow"]:
            print(f"uf: overflow: [{item['source']}] {item['path']}", file=sys.stderr)
    return int(any(mode == "block" for mode, _ in unavailable))
