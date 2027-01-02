"""uf release --check: every manifest that carries a version matches ultra_flow.__version__,
and every live suite in bench/release-suites.toml has a passing result for that version."""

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
    for manifest in (".claude-plugin/plugin.json", "gemini-extension.json"):
        for f in sorted(root.glob(f"src/ultra_flow/adapters/*/{manifest}")):
            found[f.relative_to(root).as_posix()] = json.loads(f.read_text(encoding="utf-8")).get("version")
    plugin = root / "src/ultra_flow/adapters/hermes/plugin.yaml"
    if plugin.exists():
        found[plugin.relative_to(root).as_posix()] = next((line[8:].strip() for line in plugin.read_text(encoding="utf-8").splitlines()
                                                         if line.startswith("version:")), None)
    market = root / ".claude-plugin/marketplace.json"
    if market.is_file():
        for p in json.loads(market.read_text(encoding="utf-8")).get("plugins", []):
            found[f".claude-plugin/marketplace.json ({p.get('name')})"] = p.get("version")
    return found


def suites(root: Path) -> list[str]:
    """Problems with the committed live-suite results, one line per blocking suite."""
    listed = root / "bench/release-suites.toml"
    if not listed.is_file():
        return []
    bad = []
    for name in tomllib.loads(listed.read_text(encoding="utf-8"))["suites"]:
        f = root / f"bench/results/{name}.json"
        r = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None
        if r is None:
            bad.append(f"{name}: no result at {f.relative_to(root).as_posix()}")
        elif r.get("uf_version") != __version__:
            bad.append(f"{name}: result is for uf {r.get('uf_version')} (expected {__version__})")
        elif r.get("pass") is not True:
            bad.append(f"{name}: failed {', '.join(r.get('failures', [])) or '(no failures listed)'}")
    return bad


def add(p: argparse.ArgumentParser) -> None:
    p.add_argument("--check", action="store_true", required=True, help="exit 1 when a manifest version differs")
    p.add_argument("--skip-suites", action="store_true", help="check versions only (pull requests): live suites run before a release")


def run(args: argparse.Namespace) -> int:
    found = versions(Path(args.project))
    bad = [f"{path}: {v} (expected {__version__})" for path, v in found.items() if v != __version__]
    if bad:
        print("uf: version mismatch\n" + "\n".join(bad), file=sys.stderr)
        return 1
    red = [] if args.skip_suites else suites(Path(args.project))
    if red:
        print("uf: live suites block the release\n" + "\n".join(red), file=sys.stderr)
        return 1
    print(f"uf {__version__}: {len(found)} manifests agree")
    return 0
