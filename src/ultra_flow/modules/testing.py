"""uf module test <id>: a module must fail its fail fixture and pass its pass fixture before it may block."""

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from ultra_flow import state
from ultra_flow.modules import Manifest, protocol


def dir_hash(m: Manifest) -> str:
    root = m.path.parent
    return state.content_hash(sorted(p for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts), root=root)


def run(m: Manifest) -> list[str]:
    """Problems; empty when every fixture gives the verdict its directory name expects."""
    names = {Path(f).name for f in m.fixtures}
    problems = [f"{m.id}: needs a fixtures/{n} example" for n in ("fail", "pass") if n not in names]
    for f in m.fixtures:
        d, want = m.path.parent / f, Path(f).name
        req = json.loads((d / "request.json").read_text(encoding="utf-8")) if (d / "request.json").is_file() else {}
        with tempfile.TemporaryDirectory() as tmp:
            if (d / "files").is_dir():
                shutil.copytree(d / "files", tmp, dirs_exist_ok=True)
            subprocess.run(["git", "init", "-q"], cwd=tmp, check=True)  # modules may read git state; all files are untracked
            payload = {**protocol.request(m, {"kind": m.events[0]}, Path(tmp), None, None, "block", []), **req}
            out = protocol.run(m, payload, Path(tmp))
        if out["verdict"] != want:
            problems.append(f"{m.id}: {f}: expected {want}, got {out['verdict']}" + (f" ({out['reason']})" if out.get("reason") else ""))
    return problems


def _cache(state_dir: Path) -> Path:
    return state.runs_dir(state_dir) / "module-tests.json"


def record(state_dir: Path, m: Manifest, ok: bool) -> None:
    path = _cache(state_dir)
    data = state.read_json(path) if path.exists() else {"schema_version": state.SCHEMA_VERSION}
    data[m.id] = {"hash": dir_hash(m), "passed": ok}
    path.parent.mkdir(parents=True, exist_ok=True)
    state.write_json(path, data)


def passed(state_dir: Path, m: Manifest) -> bool:
    path = _cache(state_dir)
    entry = (state.read_json(path) if path.exists() else {}).get(m.id) or {}
    return bool(entry.get("passed")) and entry.get("hash") == dir_hash(m)
