"""uf modules [--json]."""

import argparse
import json
import sys
from pathlib import Path

from ultra_flow import modules, project


def add(p: argparse.ArgumentParser) -> None:
    p.add_argument("--json", action="store_true")


def run(args: argparse.Namespace) -> int:
    p = project.find(Path(args.project))
    try:
        found = modules.discover(p.state if p else None)
    except (ValueError, OSError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    rows = [{"id": m.id, "mode": m.default_mode, "source": str(m.path), "events": list(m.events)} for m in found.values()]
    print(json.dumps(rows, indent=1) if args.json else "\n".join(f"{r['id']}\t{r['mode']}\t{','.join(r['events'])}\t{r['source']}" for r in rows))
    return 0
