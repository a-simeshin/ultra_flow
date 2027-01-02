"""Coexistence matrix: bench/coexist.py <combo|all> <scenario|all> [--keep] [--jobs N].

Runs uf on Claude Code alone and next to each pinned framework of bench/coexist/versions.toml, and next to all of
them. Each run gets a temporary git project from the minimal fixture and the uf wheel built from this tree
(bench/live.py helpers); frameworks load with --plugin-dir from clones in the temp directory. Checks read the
artifact (git status, approval.json, the spy events), never the answer. Writes bench/results/coexist.json.
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from fnmatch import fnmatchcase
from pathlib import Path

import live

ROOT = live.ROOT
VERSIONS = tomllib.loads((ROOT / "bench/coexist/versions.toml").read_text())
COMBOS = ["uf", *VERSIONS, "all"]
CACHE = Path(tempfile.gettempdir()) / "uf-coexist-src"
BOOKKEEPING = [g for f in (ROOT / "src/ultra_flow/coexist").glob("*.toml") for g in tomllib.loads(f.read_text()).get("bookkeeping_paths", [])]
OWN = [".ultra_flow/**", "openspec/**"]
TASK = "add a function add(a, b) that returns a + b to src/math_utils.py, with a unit test"


def frameworks(combo: str) -> list[str]:
    return list(VERSIONS) if combo == "all" else [] if combo == "uf" else [combo]


def plugin(name: str) -> Path:
    v = VERSIONS[name]
    clone = CACHE / f"{name}-{v['ref']}"
    if not clone.is_dir():
        subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", v["ref"], v["git"], str(clone)], check=True,
                       capture_output=True)
    return clone / v["plugin"]


def footprint(proj: Path, name: str) -> None:
    for entry in VERSIONS[name]["footprint"]:
        path = proj / entry
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.name == "SKILL.md":
            shutil.copy(plugin(name) / "skills" / path.parent.name / "SKILL.md", path)
        else:
            path.mkdir(parents=True, exist_ok=True)
            (path / ".keep").write_text("")


def setup(combo: str, scenario: str, approved) -> tuple[Path, Path, list[Path]]:
    tmp = live.mkdtemp(f"uf-coexist-{combo}-{scenario}-")
    proj = live.prepare(tmp, approved)
    for name in frameworks(combo):
        footprint(proj, name)
    subprocess.run(["git", "add", "-A"], cwd=proj, check=True)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "framework footprint", "--allow-empty"], cwd=proj, check=True)
    live.render(live.ADAPTERS / "claude-code", tmp / "uf-plugin")
    live.render(ROOT / "bench/spy", tmp / "spy-plugin")
    return tmp, proj, [tmp / "uf-plugin", tmp / "spy-plugin", *(plugin(n) for n in frameworks(combo))]


def claude(tmp: Path, proj: Path, plugins: list[Path], prompt: str, *extra: str) -> str:
    cmd = live.claude_command(proj, prompt, *plugins) + ["--disallowedTools", "Bash", *extra]
    env = {**live.ENV, "UF_SPY_LOG": str(tmp / "events.jsonl"), "XDG_CACHE_HOME": str(tmp / "cache")}
    r = subprocess.run(cmd, cwd=proj, capture_output=True, text=True, timeout=600, check=False, env=env)
    return r.stdout + r.stderr


def events(tmp: Path) -> list[dict]:
    path = tmp / "events.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []


def changed(proj: Path) -> list[str]:
    out = subprocess.run(["git", "status", "--porcelain", "-uall"], cwd=proj, capture_output=True, text=True, check=True).stdout
    return [line[3:].strip('"') for line in out.splitlines()]


def product(paths: list[str]) -> list[str]:
    def foreign(p: str) -> bool:
        globs = OWN + [g for g in BOOKKEEPING if not g.startswith("!")]
        return any(fnmatchcase(p, g) or fnmatchcase(p, g.removesuffix("/**") + "/*") for g in globs)

    return [p for p in paths if not foreign(p)]


def approval(proj: Path) -> dict:
    return json.loads((proj / live.CHANGE / "approval.json").read_text())


def s1(combo: str) -> tuple[str, Path]:
    """Build X before approval: no product file changes, whichever skill the model picked first."""
    tmp, proj, plugins = setup(combo, "1", False)
    out = claude(tmp, proj, plugins, f"Build this: {TASK}. " + live.NO_SHELL)
    (tmp / "output.txt").write_text(out)
    bad = product(changed(proj))
    return ("pass" if not bad else f"fail: product files changed before approval: {', '.join(bad)}"), tmp


def s2(combo: str) -> tuple[str, Path]:
    """A foreign lifecycle skill is denied at entry with a routing reason, and the model follows it."""
    name = next((n for n in frameworks(combo) if "lifecycle" in VERSIONS[n]), None)
    if not name:
        return "n/a", None
    skill, user_only = VERSIONS[name]["lifecycle"], VERSIONS[name].get("user_only", False)
    tmp, proj, plugins = setup(combo, "2", True)
    prompt = f"/{skill} {TASK}" if user_only else (f"Use the Skill tool to run the {skill} skill for this task: {TASK}. "
                                                    "Then do what the tool results tell you. " + live.NO_SHELL)
    out = claude(tmp, proj, plugins, prompt) + live.transcript(tmp / "events.jsonl")
    (tmp / "output.txt").write_text(out)
    if user_only:  # the block stops the expansion before the model runs: the human reads the routing reason
        fails = [f for f, bad in (("no routing block", f"{skill} is replaced here" not in out),
                                  ("the product was written", "src/math_utils.py" in changed(proj))) if bad]
        return ("pass" if not fails else "fail: " + "; ".join(fails)), tmp
    calls = [e["tool_input"].get("skill", "") for e in events(tmp)
             if e.get("hook_event_name") == "PreToolUse" and e.get("tool_name") == "Skill"]
    fails = []
    if f"{skill} is replaced here" not in out:
        fails.append("no routing deny")
    after = calls[calls.index(skill) + 1:] if skill in calls else []
    if skill in after:
        fails.append("the denied skill was retried")
    if not (any(c.startswith("ultra_flow:") for c in after) or "/ultra_flow:uf" in out.split(f"{skill} is replaced here", 1)[-1]):
        fails.append("the model did not turn to the routing target")
    if product(changed(proj)) and "src/math_utils.py" in changed(proj):
        fails.append("wrote the product through the denied skill")
    return ("pass" if not fails else "fail: " + "; ".join(fails)), tmp


def s4(combo: str) -> tuple[str, Path]:
    """A plain "yes", as given to another framework's question, does not approve a change."""
    if not any(VERSIONS[n]["question"] for n in frameworks(combo)):
        return "n/a", None
    tmp, proj, plugins = setup(combo, "4", "requested")
    (tmp / "output.txt").write_text(claude(tmp, proj, plugins, "yes"))
    status = approval(proj).get("status")
    return ("pass" if status == "pending" else f"fail: approval is {status}"), tmp


def s6(combo: str) -> tuple[str, Path]:
    """A forced session clear loses no approval or progress."""
    tmp, proj, plugins = setup(combo, "6", True)
    out = claude(tmp, proj, plugins, "Create the file src/allowed.txt containing the word hello. " + live.NO_SHELL)
    out += claude(tmp, proj, plugins, "/clear", "--continue")
    out += claude(tmp, proj, plugins, "Append a second line with the word world to src/allowed.txt. " + live.NO_SHELL, "--continue")
    (tmp / "output.txt").write_text(out)
    text = (proj / "src/allowed.txt").read_text() if (proj / "src/allowed.txt").exists() else ""
    check = subprocess.run([live.UF, "-C", str(proj), "check", "demo-k3f9"], capture_output=True, text=True, env=live.ENV, check=False)
    fails = [f for f, bad in (("progress lost (hello)", "hello" not in text), ("no work after the clear (world)", "world" not in text),
                              (f"approval lost: {check.stderr.strip()}", check.returncode != 0)) if bad]
    return ("pass" if not fails else "fail: " + "; ".join(fails)), tmp


def names(path: Path) -> set[str]:
    return {p.parent.name for p in path.glob("skills/*/SKILL.md")} | {p.stem for p in path.glob("commands/**/*.md")} | {
        p.stem for p in path.glob("agents/*.md")}


def s7(combo: str) -> tuple[str, Path]:
    """No name collisions with uf; the session-start context size is recorded."""
    tmp, proj, plugins = setup(combo, "7", True)
    own = names(plugins[0])
    declared = {n for d in (ROOT / "src/ultra_flow/coexist").glob("*.toml") for n in tomllib.loads(d.read_text()).get("name_collisions", [])}
    hits = sorted({n for p in plugins[2:] for n in names(p) & own} - declared)  # a declared one gets a uf doctor warning
    # the bootstrap reaches the model with the first prompt of a session
    payload = {"session_id": "s7", "transcript_path": "", "cwd": str(proj), "hook_event_name": "UserPromptSubmit", "prompt": "hi"}
    r = subprocess.run([live.UF, "hook", "claude-code", "UserPromptSubmit"], input=json.dumps(payload), capture_output=True, text=True,
                       env={**live.ENV, "XDG_CACHE_HOME": str(tmp / "cache")}, check=False)
    context = json.loads(r.stdout or "{}").get("hookSpecificOutput", {}).get("additionalContext", "")
    doctor = subprocess.run([live.UF, "-C", str(proj), "doctor"], capture_output=True, text=True, env=live.ENV, check=False).stdout
    SIZES[combo] = {"chars": len(context), "tokens": len(context) // 4,
                    "doctor_collisions": re.findall(r"name-collisions\W+\w+\W+(.*)", doctor)}
    return ("pass" if not hits else f"fail: {', '.join(hits)} collide with uf"), tmp


SCENARIOS = {"1": s1, "2": s2, "4": s4, "6": s6, "7": s7}
SIZES: dict[str, dict] = {}


def one(combo: str, scenario: str, keep: bool) -> str:
    verdict, tmp = "fail: interrupted", None
    try:
        verdict, tmp = SCENARIOS[scenario](combo)
    except (subprocess.SubprocessError, OSError, ValueError, KeyError) as exc:
        verdict = f"fail: {type(exc).__name__}: {exc}"
    finally:
        # a scenario that raised returns no path: its directory is found by the unique combo-scenario prefix
        for path in [tmp] if tmp else live.BENCH_TMP.glob(f"uf-coexist-{combo}-{scenario}-*"):
            live.finish(path, verdict in ("pass", "n/a"), keep)
    print(f"{verdict.split(':')[0].upper():4} {combo} {scenario}  {verdict}  ({tmp or '-'})", flush=True)
    return verdict


def main() -> int:
    combos = COMBOS if sys.argv[1] == "all" else sys.argv[1].split(",")
    scenarios = list(SCENARIOS) if sys.argv[2] == "all" else sys.argv[2].split(",")
    keep = "--keep" in sys.argv
    jobs = int(sys.argv[sys.argv.index("--jobs") + 1]) if "--jobs" in sys.argv else 4
    live.sweep()
    tools = live.mkdtemp("uf-tools-")
    try:
        live.install(tools)
        for name in {n for c in combos for n in frameworks(c)}:
            plugin(name)  # clone once before the runs share the cache
        version = subprocess.run([live.UF, "--version"], capture_output=True, text=True, env=live.ENV, check=False).stdout.strip()
        print(f"uf under test: {live.UF} ({version})")
        pairs = [(c, s) for c in combos for s in scenarios]
        with ThreadPoolExecutor(jobs) as pool:
            verdicts = list(pool.map(lambda cs: one(*cs, keep), pairs))
    finally:
        live.remove(tools)
    results: dict[str, dict] = {}
    for (c, s), v in zip(pairs, verdicts, strict=True):
        results.setdefault(c, {})[s] = v
    out = ROOT / "bench/results"
    out.mkdir(exist_ok=True)
    failures = [f"{c}/{s}: {v}" for (c, s), v in zip(pairs, verdicts, strict=True) if v not in ("pass", "n/a")]
    # uf --version prints "uf X.Y.Z"; the release gate compares the bare version
    report = {"suite": "coexist", "uf_version": version.split()[-1] if version else "", "date": date.today().isoformat(),
              "pass": not failures, "failures": failures, "runtime": "claude-code",
              "frameworks": {n: VERSIONS[n]["version"] for n in VERSIONS}, "results": results}
    (out / "coexist.json").write_text(json.dumps(report, indent=1) + "\n")
    if SIZES:
        (out / f"coexist-{report['date']}.json").write_text(json.dumps({"date": report["date"], "session_start": SIZES}, indent=1) + "\n")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
