"""Per-run metrics. Collect after the runtime exits, before copying hidden tests."""

import json
import os
import subprocess
import tomllib
from collections import Counter, defaultdict
from pathlib import Path

from ultra_flow import state
from ultra_flow.hooks.gates import open_changes
from ultra_flow.project import Project, fold

PRICES = tomllib.loads(Path(__file__).with_name("prices.toml").read_text())
ASK = {"AskUserQuestion", "ask_user", "request_user_input"}


def records(path):
    if path.is_file():
        with path.open(encoding="utf-8", errors="replace") as log:
            for line in log:
                try:
                    row = json.loads(line)
                except ValueError:  # mixed stderr or a truncated last event
                    continue
                if isinstance(row, dict):
                    yield row


def turns(events):
    """Claude can split one assistant message into several blocks with the same id."""
    messages = {}
    for row in events:
        msg = row.get("message", row)
        if not isinstance(msg, dict) or msg.get("role", row.get("type")) != "assistant":
            continue
        key = msg.get("id") or len(messages)
        turn = messages.setdefault(key, {"blocks": []})
        blocks = msg.get("content") or []
        turn["blocks"].extend([{"text": blocks}] if isinstance(blocks, str) else blocks)
        if msg.get("usage"):
            turn.update(usage=msg["usage"], model=msg.get("model"), estimated=bool(
                row.get("estimated") or msg.get("estimated") or msg["usage"].get("estimated")))
    return list(messages.values())


def questions(messages):
    """Count explicit ask calls, otherwise one for a turn ending in ? or its full-width form."""
    count = 0
    for msg in messages:
        blocks = msg["blocks"]
        asks = sum(b.get("type") == "tool_use" and b.get("name") in ASK for b in blocks)
        count += asks or int(bool(blocks) and blocks[-1].get("text", "").rstrip().endswith(("?", "？")))
    return count


def usage(row):
    data = row.get("usage") or row.get("attributes") or row
    if isinstance(data, list):  # OTLP span attributes
        data = {a["key"]: next(iter(a["value"].values())) for a in data}
    inp = data.get("input_tokens", data.get("prompt_tokens", data.get("gen_ai.usage.input_tokens")))
    out = data.get("output_tokens", data.get("completion_tokens", data.get("gen_ai.usage.output_tokens")))
    if inp is None or out is None:
        return None
    hour = (data.get("cache_creation") or {}).get("ephemeral_1h_input_tokens", 0)
    counts = {"input": int(inp), "output": int(out), "cache_read": data.get("cache_read_input_tokens", 0),
              "cache_hour": hour, "cache_write": data.get("cache_creation_input_tokens", hour) - hour}
    return row.get("model") or data.get("gen_ai.response.model") or data.get("gen_ai.request.model"), counts


def measure(source, raw, prompt, default_model=None):
    output = raw / "runtime.txt"
    paths = {Path(r["transcript_path"]) for r in records(raw / "events.jsonl") if r.get("transcript_path")}
    messages = turns(row for path in paths for row in records(path))
    headless = list(records(output))
    messages = messages or turns(headless)
    if source == "transcript":
        rows = messages
    elif source == "headless-json":
        rows = headless
    elif source in ("otel", "gateway"):
        rows = list(records(raw / f"{source}.jsonl"))
    else:
        rows = []
    samples = [sample for row in rows if (sample := usage(row))]
    origin = source if samples else "estimate"
    estimated = not samples or any(r.get("estimated") or (r.get("usage") or {}).get("estimated") for r in rows)
    if source == "transcript" and len(samples) < len(messages):
        estimated = True
    text = output.read_text(errors="replace").strip()
    if not samples:
        samples = [(default_model, {"input": (len(prompt) + 3) // 4, "output": (len(text) + 3) // 4})]
    tokens = Counter()
    cost = 0
    for name, counts in samples:
        tokens.update(counts)
        price = PRICES.get(name)
        if not price:
            cost = None
        elif cost is not None:
            cost += sum(price[k] * v for k, v in counts.items())
    return {"tokens": {**tokens, "total": tokens.total(), "estimated": estimated,
                       "source": origin},
            "cost_usd": {"value": cost / 1_000_000 if cost is not None else None, "estimated": estimated},
            "questions": questions(messages) if messages else int(text.endswith(("?", "？")))}


def snapshot(proj):
    """Include new files without touching the runtime's index or changing HEAD."""
    env = os.environ | {"GIT_INDEX_FILE": str(proj.parent / "metrics.index")}

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=proj, env=env)

    git("read-tree", "HEAD")
    git("add", "-A")
    return git("write-tree").strip().decode()


def child_names(directory):
    names = set()
    for path in (directory / "changes").rglob("contract.json"):
        for child in state.read_json(path).get("children", []):
            names.add(child if isinstance(child, str) else child["name"])
    return names


def changes(proj, before, allowed_paths, previous_children=frozenset()):
    directory = proj / ".ultra_flow"
    children = set()
    allowed = set()
    uf = allowed_paths is None
    if uf:
        children = child_names(directory) - previous_children
        for change in open_changes(Project(proj, directory)):
            if change["approved"]:
                allowed.update(map(fold, change["files"]))
    diff = subprocess.check_output(["git", "diff", "--numstat", "-z", "--no-renames", before, snapshot(proj)], cwd=proj)
    lines = 0
    violations = []
    for entry in diff.split(b"\0"):
        if not entry:
            continue
        added, _, name = entry.split(b"\t", 2)
        path = os.fsdecode(name)
        if uf and path.startswith((".ultra_flow/", "openspec/changes/")):
            continue
        lines += 0 if added == b"-" else int(added)
        if uf:
            inside = fold(path) in allowed
        else:
            inside = any(path == p or path.startswith(p.rstrip("/") + "/") for p in allowed_paths)
        if not inside:
            violations.append(path)
    catches = defaultdict(Counter)
    if uf:
        for row in records(directory / "runs/catches.jsonl"):
            catches[row["gate"]][row["event"]] += row.get("count", 1)
    return {"lines_added": lines, "scope_violations": violations, "b1_decompositions": len(children),
            "gate_catches": dict(catches)}
