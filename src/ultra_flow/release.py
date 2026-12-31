"""uf release --check: every manifest that carries a version matches ultra_flow.__version__."""

import argparse
import json
import sys
import tomllib
from pathlib import Path

from ultra_flow import __version__


def versions(root: Path) -> dict[str, str]:
    """Version per manifest under the repository root, relative path -> version."""
    found = {}
    if (root / "pyproject.toml").is_file():
        found["pyproject.toml"] = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    for f in sorted(root.glob("src/ultra_flow/adapters/*/.claude-plugin/plugin.json")):
        found[f.relative_to(root).as_posix()] = json.loads(f.read_text(encoding="utf-8")).get("version")
    market = root / ".claude-plugin/marketplace.json"
    if market.is_file():
        for p in json.loads(market.read_text(encoding="utf-8")).get("plugins", []):
            found[f".claude-plugin/marketplace.json ({p.get('name')})"] = p.get("version")
    return found


def add(p: argparse.ArgumentParser) -> None:
    p.add_argument("--check", action="store_true", required=True, help="exit 1 when a manifest version differs")


def run(args: argparse.Namespace) -> int:
    found = versions(Path(args.project))
    bad = [f"{path}: {v} (expected {__version__})" for path, v in found.items() if v != __version__]
    if bad:
        print("uf: version mismatch\n" + "\n".join(bad), file=sys.stderr)
        return 1
    print(f"uf {__version__}: {len(found)} manifests agree")
    return 0
