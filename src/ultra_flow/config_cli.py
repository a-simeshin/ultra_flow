"""uf config list|get."""

import argparse
import json
import sys
from pathlib import Path

from ultra_flow import config, project


def add(p: argparse.ArgumentParser) -> None:
    p.add_argument("action", choices=["list", "get"])
    p.add_argument("key", nargs="?")
    p.add_argument("--json", action="store_true")
    p.add_argument("--project-only", action="store_true", help="ignore the user layer, as uf ci does")


def run(args: argparse.Namespace) -> int:
    p = project.find(Path(args.project))
    state = p.state if p else None
    try:
        cfg = config.load(state, args.project_only)
        if args.action == "list":
            line = config.weakened(state, cfg)
    except (OSError, ValueError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    if args.action == "get":
        if args.key not in cfg:
            print(f"uf: {args.key}: not set", file=sys.stderr)
            return 1
        value, source = cfg[args.key]
        print(json.dumps({"key": args.key, "value": value, "source": source}) if args.json else f"{value}\t{source}")
        return 0
    rows = [{"key": k, "value": v, "source": s} for k, (v, s) in sorted(cfg.items())]
    if args.json:
        print(json.dumps({"weakened": line, "values": rows}, indent=1))
        return 0
    if line:
        print(line)
    print("\n".join(f"{r['key']} = {json.dumps(r['value'])}\t{r['source']}" for r in rows))
    return 0
