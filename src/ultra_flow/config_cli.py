"""uf config list|get|set|apply."""

import argparse
import json
import os
import sys
from pathlib import Path

from ultra_flow import config, config_set, project, state


def add_runtime(p: argparse.ArgumentParser) -> None:
    p.add_argument("--runtime", default=os.environ.get("UF_RUNTIME", "claude-code"),
                   help="runtime for review.models (default: UF_RUNTIME or claude-code)")


def add(p: argparse.ArgumentParser) -> None:
    add_runtime(p)
    p.add_argument("action", choices=["list", "get", "set", "apply"])
    p.add_argument("key", nargs="?", help="the setting; for apply, the nonce")
    p.add_argument("value", nargs="?")
    p.add_argument("--user", action="store_true", help="set writes the user layer instead of the project")
    p.add_argument("--json", action="store_true")
    p.add_argument("--project-only", action="store_true", help="ignore the user layer, as uf ci does")


def run(args: argparse.Namespace) -> int:
    p = project.find(Path(args.project))
    state_dir = p.state if p else None
    if args.action in ("set", "apply"):
        if state_dir is None or not args.key or (args.action == "set") != (args.value is not None):
            print("uf: usage: uf config set [--user] <key> <value> | uf config apply <nonce>, inside a uf project", file=sys.stderr)
            return 1
        try:
            if args.action == "set":
                print(config_set.set_value(state_dir, args.key, args.value, args.user, runtime=args.runtime))
            else:
                print(f"uf: applied {', '.join(config_set.apply(state_dir, args.key))}")
        except (OSError, ValueError, state.StateError) as exc:
            print(f"uf: {exc}", file=sys.stderr)
            return 1
        return 0
    try:
        cfg = config.load(state_dir, args.project_only)
        if args.action == "list":
            from ultra_flow import providers

            line = config.weakened(state_dir, cfg)
            if p:
                for key, choice in providers.choices(p, cfg):
                    cfg[f"providers.{key}"] = choice.kind, choice.reason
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
