"""Level A readiness: while an enabled A principle fails, only a readiness change fixing exactly those may run."""

import hashlib
import subprocess

from ultra_flow import state
from ultra_flow.project import Project

RELAXED = ("a1", "b3")  # B3 cannot prove a failure without a working check
WEAKENED = "Weakened guarantees: readiness change, A1 warn, B3 warn"


def _key(p: Project) -> str:
    h = hashlib.sha256()
    for name in ("config.toml", "principles.toml"):
        path = p.state / name
        h.update(path.read_bytes() if path.is_file() else b"")
    return h.hexdigest()


def failing(p: Project, fresh: bool = False) -> list[str]:
    """Enabled Level A principles that fail in block mode; cached per HEAD SHA and settings.

    Applies once setup has selected principles (principles.toml exists): before setup nothing was enabled."""
    from ultra_flow.principles import config as selection
    from ultra_flow.principles.doctor import principle_rows

    if not (p.state / selection.FILE).is_file():
        return []

    head = subprocess.run(["git", "rev-parse", "--verify", "--quiet", "HEAD"], cwd=p.root, capture_output=True, text=True, check=False)
    cache, key = p.state / "runs" / "doctor" / f"{head.stdout.strip() or 'no-head'}.json", _key(p)
    if not fresh and cache.is_file():
        data = state.read_json(cache)
        if data.get("settings") == key:
            return data["failing"]
    rows = principle_rows(p, str)
    result = sorted(r["id"] for r in rows if r["id"].startswith("A") and r["status"] == "fail")
    state.write_json(cache, {"schema_version": state.SCHEMA_VERSION, "settings": key, "failing": result})
    return result


def contract(p: Project, change: str) -> dict:
    path = p.state / "changes" / change / "contract.json"
    return state.read_json(path) if path.is_file() else {}


def is_readiness(p: Project, change: str) -> bool:
    return contract(p, change).get("kind") == "readiness"


def refusal(p: Project, change: str) -> str | None:
    """Why this change may not be approved or built while Level A fails, or None."""
    bad = failing(p)
    c = contract(p, change)
    if not bad or c.get("kind") == "readiness" and sorted(c.get("fixes") or []) == bad:
        return None
    return (f"Level A principles fail: {', '.join(bad)}. Only a readiness change with kind = \"readiness\" and "
            f"fixes = {bad} may run now.\nNext: propose one with uf init --readiness (or the setup skill), then approve it.")
