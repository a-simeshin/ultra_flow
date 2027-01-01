"""Convert a validated OpenSpec change to a v1 contract."""

import re
import shutil
import subprocess
from pathlib import Path

from ultra_flow import journal, project, state
from ultra_flow.contract import model

TASK = re.compile(r"^- \[[ xX]\] (\d+(?:\.\d+)*)\b(.*)$")
FIELD = re.compile(r"^\s+- (Files|Tests|Depends|EstimateLines):(.*)$")
SCENARIO = re.compile(r"^#### Scenario:[ \t]*(.+?)\s*$", re.MULTILINE)


def tasks(path: Path) -> list[dict]:
    result = []
    current = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("- ["):
            current = None
            if match := TASK.match(line):
                current = {"id": match[1], "title": match[2].strip(), "files": [], "tests": [], "depends": []}
                result.append(current)
        elif current and (field := FIELD.match(line)):
            if field[1] == "EstimateLines":
                if not field[2].strip().isdecimal():
                    raise state.StateError("estimate_lines: expected a non-negative integer")
                current["estimate_lines"] = int(field[2])
                continue
            current[field[1].lower()].extend(v.strip().strip("`") for v in field[2].split(",") if v.strip())
    for task in result:
        task["files"] = model.files({"tasks": [task]})
    return result


def _normalize(path: Path, data: bytes) -> bytes:
    if path.name == "tasks.md":
        return re.sub(rb"- \[[xX]\]", b"- [ ]", data)
    return data


def plan_hash(change: Path) -> str:
    paths = [p for p in change.rglob("*") if p.name != ".openspec.yaml" and p.is_file()]
    return state.content_hash(paths, root=change, normalize=_normalize)


def check_name(name: str) -> None:
    if not name or name in (".", "..") or Path(name).name != name or name.startswith("-"):
        raise state.StateError(f"invalid change name: {name!r}")


def validate(p: project.Project, name: str) -> None:
    check_name(name)
    try:
        validation = subprocess.run(
            [shutil.which("openspec") or "openspec", "validate", name, "--strict", "--no-interactive"],
            cwd=p.root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False,
        )
    except FileNotFoundError:
        raise state.StateError("openspec not found. Install with npm i -g @fission-ai/openspec") from None
    if validation.returncode:
        raise state.StateError(validation.stdout.strip() or "openspec validate failed")


def scenarios(change: Path) -> list[dict]:
    return [
        {"name": scenario, "source": spec.relative_to(change).as_posix()}
        for spec in sorted(change.glob("specs/**/*.md"))
        for scenario in SCENARIO.findall(spec.read_text(encoding="utf-8"))
    ]


def convert(p: project.Project, name: str) -> None:
    validate(p, name)
    change = p.root / "openspec" / "changes" / name
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=p.root, capture_output=True, text=True, check=False)
    if head.returncode:
        raise state.StateError(head.stderr.strip())
    contract = {
        "schema_version": state.SCHEMA_VERSION,
        "name": name,
        "source": "openspec",
        "mode": "owner",
        "class": "XS",  # the proposal's Class line overrides it below
        "limits": {},
        "issue": None,
        "base_sha": head.stdout.strip(),
        "plan_hash": plan_hash(change),
        "tasks": tasks(change / "tasks.md"),
        "scenarios": scenarios(change),
    }
    proposal = change / "proposal.md"
    declared = re.search(r"^\s*Class:\s*(XS|S|M|L)\b", proposal.read_text(encoding="utf-8"), re.MULTILINE) if proposal.is_file() else None
    if declared:
        contract["class"] = declared[1]
    waived = EXCEPTIONS.search(proposal.read_text(encoding="utf-8")) if proposal.is_file() else None
    if waived:  # a project page may override an enforced corporate page on these topics
        contract["knowledge_exceptions"] = sorted({t.strip().strip("`") for t in waived[1].split(",") if t.strip()})
    if problems := model.validate(contract):
        raise state.StateError("\n".join(problems))
    state.write_json(p.state / "changes" / name / "contract.json", contract)
    journal.append(p.state, name, "contract", source="openspec", base_sha=contract["base_sha"], plan_hash=contract["plan_hash"])


EXCEPTIONS = re.compile(r"(?mi)^\W*knowledge exceptions\W*:\**[ \t]*(.+)$")
OP = re.compile(r"^## (ADDED|MODIFIED|REMOVED|RENAMED) Requirements\s*$")
REQUIREMENT = re.compile(r"^### Requirement:[ \t]*(.+?)\s*$")


def requirements(change: Path) -> list[dict]:
    """Each requirement block of the change's spec deltas: capability, operation, name and scenario names."""
    out = []
    for spec in sorted(change.glob("specs/*/spec.md")):
        op = None
        for line in spec.read_text(encoding="utf-8").splitlines():
            if m := OP.match(line):
                op = m[1]
            elif line.startswith("## "):
                op = None
            elif op and (m := REQUIREMENT.match(line)):
                out.append({"capability": spec.parent.name, "op": op, "name": m[1], "scenarios": []})
            elif op and out and (m := SCENARIO.match(line)):
                out[-1]["scenarios"].append(m[1])
    return out


def overlaps(p: project.Project, name: str) -> list[str]:
    """MODIFIED requirements of this change that another unarchived change also modifies."""
    changes = p.root / "openspec" / "changes"
    mine = {(r["capability"], r["name"]) for r in requirements(changes / name) if r["op"] == "MODIFIED"}
    problems = []
    for other in sorted(d for d in changes.iterdir() if d.is_dir() and d.name not in ("archive", name)):
        for r in requirements(other):
            if r["op"] == "MODIFIED" and (r["capability"], r["name"]) in mine:
                problems.append(f'{r["capability"]}: requirement "{r["name"]}" is also MODIFIED by open change {other.name}; '
                                "archive one change first and rebase the other on the live spec")
    return problems


def archive(p: project.Project, name: str) -> list[str]:
    """openspec archive one change, then the scenarios missing from the live spec, named with their requirement."""
    check_name(name)
    expected = [r for r in requirements(p.root / "openspec" / "changes" / name) if r["op"] in ("ADDED", "MODIFIED")]
    try:
        r = subprocess.run([shutil.which("openspec") or "openspec", "archive", name, "--yes"], cwd=p.root,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False)
    except FileNotFoundError:
        raise state.StateError("openspec not found. Install with npm i -g @fission-ai/openspec") from None
    if r.returncode or "Aborted" in r.stdout:
        raise state.StateError(r.stdout.strip() or "openspec archive failed")
    missing = []
    for req in expected:
        live = p.root / "openspec" / "specs" / req["capability"] / "spec.md"
        have = set(SCENARIO.findall(live.read_text(encoding="utf-8"))) if live.is_file() else set()
        missing += [f'{req["capability"]}: requirement "{req["name"]}" lost scenario "{s}" in the live spec'
                    for s in req["scenarios"] if s not in have]
    journal.append(p.state, name, "archived", missing=len(missing))
    return missing
