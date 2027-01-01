"""Select whole OKF pages from local knowledge bases."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

from ultra_flow import config, packs, project, state
from ultra_flow.contract.openspec import check_name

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


def layers(directory: Path | None):
    if directory:
        yield "project", directory / "knowledge"
    if user := config.user_okf_path():
        yield "user", user
    yield "bundle", BUNDLE
    if directory:
        for pack in sorted(packs.installed(directory).values(), key=lambda p: p.name):
            yield "bundle", pack.root / "knowledge"


def dictionary(body: str):
    aliases = False
    for line in body.splitlines():
        if line.startswith("#") or line.strip().lower() == "aliases:":
            aliases = line.strip("# :").lower() == "aliases"
        elif not aliases and (entry := re.fullmatch(r"-\s+([^\s:]+):\s+\S.*", line)):
            yield entry[1]


def select(directory: Path | None, requested: set[str], vocab: bool = False) -> list:
    items = []
    known = set()
    topic_sources = {}
    for source, root in layers(directory):
        for path in sorted(root.rglob("*.md")):
            if path.name == "index.md" or path.is_symlink() or any(part.startswith(".") for part in path.relative_to(root).parts):
                continue
            text = path.read_text(encoding="utf-8")
            fields, body = page(text)
            if path == root / "tags.md":
                if vocab:
                    known.update(dictionary(body))
                continue
            tags = set(fields.get("tags", []))
            if vocab:
                known.update(tags)
            elif tags and tags <= requested:
                topic = fields.get("topic")
                if topic and topic_sources.setdefault(topic, source) != source:
                    continue
                version = fields.get("version") or fields.get("timestamp") or hashlib.sha256(text.encode()).hexdigest()
                items.append({
                    "source": source, "path": str(path), "version": version,
                    "tags": sorted(tags), "topic": topic or ",".join(sorted(tags)),
                    "enforce": fields.get("enforce", "").lower() == "true", "body": body,
                })
    return sorted(known) if vocab else items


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
        result = select(directory, tags, args.vocab)
    except (OSError, ValueError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    elif args.vocab:
        print("\n".join(result))
    else:
        for item in result:
            print(f"[{item['source']}] {item['path']} ({item['version']})\n{item['body']}")
    return 0
