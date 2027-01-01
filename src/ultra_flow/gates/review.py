"""Plan review verdicts in .ultra_flow/changes/<name>/review.md: one section per reviewer run, at most two cycles."""

import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

from ultra_flow import config, journal, state
from ultra_flow.contract import openspec
from ultra_flow.project import Project, find

MAX_CYCLES = 2
VERDICTS = ("PASS", "FAIL")
SECTION = re.compile(r"^## (.+) \(cycle (\d+)\)$", re.MULTILINE)


def file(project: Project, change: str) -> Path:
    return project.state / "changes" / change / "review.md"


def plan_hash(project: Project, change: str) -> str:
    """The reviewed plan: the contract plus the OpenSpec change files when they exist."""
    contract = project.state / "changes" / change / "contract.json"
    if not contract.is_file():
        raise state.StateError(f"no change {change}")
    plan = project.root / "openspec" / "changes" / change
    text = state.content_hash([contract]) + ("\n" + openspec.plan_hash(plan) if plan.is_dir() else "")
    return hashlib.sha256(text.encode()).hexdigest()


def _field(body: str, name: str) -> str:
    m = re.search(rf"^{name}: (\S+)$", body, re.MULTILINE)
    return m[1] if m else ""


def runs(project: Project, change: str) -> list[dict]:
    path = file(project, change)
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    heads = list(SECTION.finditer(text))
    out = []
    for i, m in enumerate(heads):
        body = text[m.end():heads[i + 1].start() if i + 1 < len(heads) else len(text)]
        out.append({"model": m[1], "cycle": int(m[2]), "verdict": _field(body, "Verdict"), "plan_hash": _field(body, "Plan hash"),
                    "findings": body.split("\nPlan hash: ", 1)[-1].partition("\n")[2].strip()})
    return out


def status(project: Project, change: str) -> dict:
    """PASS only when every configured model passed the current plan in the latest cycle."""
    all_runs = runs(project, change)
    cycle = max((r["cycle"] for r in all_runs), default=0)
    latest = {r["model"]: r for r in all_runs if r["cycle"] == cycle}  # a model's last run in the cycle wins
    models = config.load(project.state).get("review.models", (None, ""))[0] or list(latest)
    current = plan_hash(project, change)
    if not latest:
        verdict = "none"
    elif any(r["plan_hash"] != current for r in latest.values()):
        verdict = "stale"
    elif any(r["verdict"] == "FAIL" for r in latest.values()):
        verdict = "unresolved" if cycle >= MAX_CYCLES else "FAIL"
    elif all(latest.get(m, {}).get("verdict") == "PASS" for m in models):
        verdict = "PASS"
    else:
        verdict = "pending"
    return {"verdict": verdict, "cycle": cycle, "models": list(latest.values()), "expected": list(models)}


def unresolved_line(change: str) -> str:
    return (f"Next: the review of {change} stays unresolved after {MAX_CYCLES} cycles; "
            f"hand the findings in .ultra_flow/changes/{change}/review.md to the human")


def record(project: Project, change: str, model: str, verdict: str, findings: str) -> int:
    """Append one reviewer run; the cycle advances when the model already ran in it or the plan changed. Returns it."""
    if verdict not in VERDICTS:
        raise state.StateError(f"verdict must be one of {', '.join(VERDICTS)}")
    current = plan_hash(project, change)
    all_runs = runs(project, change)
    cycle = max((r["cycle"] for r in all_runs), default=1)
    this = [r for r in all_runs if r["cycle"] == cycle]
    if any(r["model"] == model or r["plan_hash"] != current for r in this):
        cycle += 1
    if cycle > MAX_CYCLES:
        raise state.StateError(unresolved_line(change))
    path = file(project, change)
    old = path.read_text(encoding="utf-8") if path.is_file() else ""
    section = f"## {model} (cycle {cycle})\n\nVerdict: {verdict}\nPlan hash: {current}\n\n{findings.strip()}\n"
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write((old.rstrip() + "\n\n" if old.strip() else "") + section)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    journal.append(project.state, change, "review", model=model, verdict=verdict, cycle=cycle, plan_hash=current)
    return cycle


def add(p) -> None:
    sub = p.add_subparsers(dest="action", required=True)
    rec = sub.add_parser("record", help="append one reviewer run to review.md")
    rec.add_argument("change")
    rec.add_argument("--model", required=True)
    rec.add_argument("--verdict", required=True, choices=VERDICTS)
    rec.add_argument("--findings", required=True, help="a file with the findings, or - for stdin")
    st = sub.add_parser("status", help="the aggregate verdict of the latest cycle")
    st.add_argument("change")
    st.add_argument("--json", action="store_true")


def run(args) -> int:
    p = find(Path(args.project))
    if p is None:
        print("uf: not inside a uf project", file=sys.stderr)
        return 2
    try:
        if args.action == "record":
            text = sys.stdin.read() if args.findings == "-" else Path(args.findings).read_text(encoding="utf-8")
            print(f"uf: {args.change}: {args.model} {args.verdict} recorded in cycle {record(p, args.change, args.model, args.verdict, text)}")
            from ultra_flow import auto

            if line := auto.approve_after_review(p, args.change):
                print(line)
            return 0
        s = status(p, args.change)
    except (OSError, state.StateError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(s))
    else:
        print(f"{args.change}: {s['verdict']} (cycle {s['cycle']})")
        print("".join(f"  {r['model']}: {r['verdict']}\n" for r in s["models"]), end="")
        if s["verdict"] == "unresolved":
            print(unresolved_line(args.change))
    return 0
