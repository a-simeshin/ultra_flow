"""Report infrastructure plan evidence without storing resource values."""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from ultra_flow import config, journal, project
from ultra_flow.contract.openspec import check_name
from ultra_flow.stacks.detect import SKIP

ACTIONS = {
    ("delete",): "destroyed",
    ("delete", "create"): "replaced",
    ("create", "delete"): "replaced",
    ("update",): "changed",
    ("create",): "created",
}


def blast_radius(plan: dict) -> dict[str, list[str]]:
    if not isinstance(plan, dict) or plan.get("errored") or not isinstance(plan.get("resource_changes"), list):
        raise ValueError("expected a successful terraform show -json plan with resource_changes")
    groups = {name: [] for name in ACTIONS.values()}
    for resource in plan["resource_changes"]:
        try:
            address = resource["address"]
            actions = tuple(resource["change"]["actions"])
            if not isinstance(address, str) or not address:
                raise ValueError("missing resource address")
            if actions not in (("read",), ("no-op",)):
                groups[ACTIONS[actions]].append(address)
        except (KeyError, TypeError) as exc:
            raise ValueError("invalid resource change or unsupported plan action") from exc
    return groups


def plan_only(path: Path) -> bool:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        data = json.loads(text)
        runs = data.get("run") if isinstance(data, dict) else None
        return isinstance(runs, dict) and bool(runs) and all(
            isinstance(run, dict) and run.get("command") == "plan" for run in runs.values()
        )
    # Only a direct run attribute counts. Nested variables can also be named command.
    text = re.sub(r'"(?:\\.|[^"\\])*"|/\*.*?\*/|(?:#|//)[^\n]*', '""', text, flags=re.DOTALL)
    depth = runs = 0
    in_run = planned = False
    for token in re.finditer(r'\brun\s+""\s*\{|[{}]|\bcommand\s*=\s*plan\b', text):
        value = token.group()
        if value.endswith("{"):
            if depth == 0:
                in_run, planned = value.startswith("run"), False
                runs += int(in_run)
            depth += 1
        elif value == "}":
            depth -= 1
            if depth == 0 and in_run and not planned:
                return False
        elif depth == 1 and in_run:
            planned = True
    return runs > 0 and depth == 0


def warnings(root: Path) -> list[str]:
    flagged = []
    for folder, dirs, names in root.walk():
        dirs[:] = sorted(set(dirs) - SKIP - {".terraform"})
        for name in sorted(names):
            if name.endswith((".tftest.hcl", ".tofutest.hcl", ".tftest.json", ".tofutest.json")):
                path = folder / name
                if not path.is_symlink() and plan_only(path):
                    flagged.append(path.relative_to(root).as_posix())
    return flagged


def live_plan(root: Path) -> dict:
    tofu = any(root.glob("*.tofu")) or any(root.glob("*.tofu.json"))
    tool = "tofu" if tofu or not shutil.which("terraform") and shutil.which("tofu") else "terraform"
    with tempfile.TemporaryDirectory() as tmp:
        saved = str(Path(tmp) / "plan")
        subprocess.run([tool, "plan", "-input=false", f"-out={saved}"], cwd=root, check=True, stdout=subprocess.DEVNULL)
        return json.loads(subprocess.check_output([tool, "show", "-json", saved], cwd=root))


def add(p: argparse.ArgumentParser) -> None:
    plan = p.add_subparsers(required=True).add_parser("plan")
    plan.add_argument("change")
    plan.add_argument("--from", dest="source", type=Path, metavar="FILE", help="read terraform show -json output")


def run(args: argparse.Namespace) -> int:
    root = Path(args.project).resolve()
    p = project.find(root)
    if p is None:
        print("uf: not inside a uf project", file=sys.stderr)
        return 2
    try:
        check_name(args.change)
        if not (p.state / "changes" / args.change / "contract.json").is_file():
            raise ValueError(f"no change {args.change}")
        if args.source:
            plan = json.loads(args.source.read_text(encoding="utf-8"))
        else:
            grant, source = config.load(p.state).get("infra.readonly_credentials", (False, None))
            if grant is not True or source not in ("project", "user"):
                raise ValueError("provide --from FILE (terraform show -json) or grant infra.readonly_credentials = true")
            plan = live_plan(root)
        groups = blast_radius(plan)
        flagged = warnings(root)
        journal.append(p.state, args.change, "infra_plan", resources=groups, plan_only=flagged)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    print(f"{args.change} blast radius")
    for name, addresses in groups.items():
        print(f"{name}: {len(addresses)}")
        for address in addresses:
            print(f"  {address}")
    for path in flagged:
        print(f"warning: {path} is plan-only")
    return 0
