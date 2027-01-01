"""Discover local knowledge sources without starting servers or reading notes."""

import json
import os
import shutil
import sys
import tomllib
from pathlib import Path

from ultra_flow import config, project


def _servers(root):
    home = Path.home()
    settings = [home / ".claude.json", root / ".mcp.json"]
    for env, directory, file in (
        ("CLAUDE_CONFIG_DIR", ".claude", "settings.json"),
        ("GIGACODE_HOME", ".gigacode", "settings.json"),
        ("QWEN_HOME", ".qwen", "settings.json"),
        ("CODEX_HOME", ".codex", "config.toml"),
    ):
        settings.extend([Path(os.environ.get(env) or home / directory) / file, root / directory / file])
    settings.extend([config.user_file().parents[1] / "opencode/opencode.json", root / "opencode.json"])
    names = set()
    for path in settings:
        try:
            load = tomllib.loads if path.suffix == ".toml" else json.loads
            data = load(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        for key in ("mcpServers", "mcp_servers", "mcp"):
            servers = data.get(key)
            if isinstance(servers, dict):
                names.update(name for name, entry in servers.items() if isinstance(entry, dict)
                             and entry.get("enabled") is not False and not entry.get("disabled"))
    return sorted(names)


def _paths(cfg, key, root, default=()):
    paths = cfg.get(key, (default,))[0]
    if not isinstance(paths, (tuple, list)) or not all(isinstance(p, str) and p.strip() for p in paths):
        raise ValueError(f"{key} must be a list of paths")
    return [root / Path(p).expanduser() for p in paths]


def _context7(servers):
    return bool(shutil.which("ctx7") or any(name.casefold() == "context7" for name in servers))


def detect(root):
    from ultra_flow import profile_cli

    p = project.find(root)
    cfg = config.load(p.state if p else None)
    root = p.root if p else root.resolve()
    roots = _paths(cfg, "locate.roots", root, profile_cli.answers().get("repositories.roots", []))
    roots += _paths(cfg, "modules.knowledge-obsidian.params.vaults", root)
    vaults = {str(marker.parent) for folder in roots for marker in folder.rglob(".obsidian") if marker.is_dir()}
    servers = _servers(root)
    okf = config.user_okf_path()
    return {"context7": _context7(servers), "vaults": sorted(vaults), "mcp_servers": servers,
            "okf_path": str(okf) if okf and okf.is_dir() else None}


def missing(p):
    cfg = config.load(p.state)
    if config.mode(cfg, "knowledge-user") != "off" and (okf := config.user_okf_path()) and not okf.is_dir():
        yield "knowledge-user", f"Restore the OKF directory at {okf} or update okf_path"
    if config.mode(cfg, "knowledge-obsidian") != "off":
        absent = [str(v) for v in _paths(cfg, "modules.knowledge-obsidian.params.vaults", p.root) if not (v / ".obsidian").is_dir()]
        if absent:
            yield "knowledge-obsidian", "Restore the selected Obsidian vaults or update their paths: " + ", ".join(absent)
    server = cfg.get("modules.knowledge-mcp.params.id", (None,))[0]
    context7 = cfg.get("network.context7", (False,))[0] is True and config.mode(cfg, "knowledge-context7") != "off"
    if server or context7:
        servers = _servers(p.root)
        if server and config.mode(cfg, "knowledge-mcp") != "off" and server not in servers:
            yield "knowledge-mcp", f"Configure the {server} MCP server in your runtime settings"
        if context7 and not _context7(servers):
            yield "knowledge-context7", "Install ctx7 or configure the Context7 MCP server"


def add(parser):
    parser.add_subparsers(required=True).add_parser("detect").add_argument("--json", action="store_true")


def run(args):
    try:
        found = detect(Path(args.project))
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(found))
    else:
        print("Context7:", "available" if found["context7"] else "not found")
        print("Obsidian vaults:", ", ".join(found["vaults"]) or "none")
        print("MCP servers:", ", ".join(found["mcp_servers"]) or "none")
        print("OKF:", found["okf_path"] or "not found")
    return 0
