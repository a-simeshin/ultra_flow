"""Render flow/ into per-runtime adapters: pure formatters, deterministic output."""

import json
import re
import tomllib
from pathlib import Path

from ultra_flow import __version__, runtimes
from ultra_flow.hooks import dialects

PLUGIN = "ultra_flow"
PREFIX = {"plugin": f"{PLUGIN}:", "flat": "uf-"}
FLOW = Path(__file__).resolve().parents[3] / "flow"
SHIMS = FLOW.parent / "shims"
SLOT_NAME = re.compile(r"[A-Za-z0-9._-]+")
SLOT = re.compile(r"{{SLOT:(" + SLOT_NAME.pattern + r")}}")


def native_event(runtime: dict, kind: str) -> str:
    return next(name for name, k in dialects.get(runtime["dialect"]).KINDS.items() if k == kind)


def matcher(runtime: dict, tools: list[str]) -> str:
    return "|".join(native for native, canonical in runtime["tool_map"].items() if canonical in tools)


def fill(text: str, runtime: dict, slots: dict[str, str] | None = None) -> str:
    text = text.replace("{{TOOL:read}}", runtime.get("read_tool") or matcher(runtime, ["read"]))
    style = runtime["command_style"]
    prefix = PREFIX[runtime["namespace"]]
    text = re.sub(r"{{CMD:([\w.-]+)}}", lambda m: style.replace("x", prefix + m[1]), text)

    def instruction(match: re.Match) -> str:
        name = match[1]
        argument = f"-- {name}" if name.startswith("-") else name
        default = slots[name].rstrip() + "\n\n" if slots and name in slots else ""
        return default + f"Run `uf slot show {argument}` and follow its output."

    return SLOT.sub(instruction, text)


def dump(data: dict) -> str:
    return json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def prompts(runtime: dict, flow: dict, kind: str) -> dict[str, str]:
    """Plugin loaders qualify local names with the manifest name at discovery."""
    prefix = PREFIX["flat"] if runtime["namespace"] == "flat" else ""
    out = {}
    for name, text in flow[kind].items():
        path = f"{kind}/{prefix}{name}" + ("/SKILL.md" if kind == "skills" else "")
        if prefix and text.startswith("---\n"):
            header, sep, body = text[4:].partition("\n---")
            header = re.sub(r"""^(name:[ \t]*["']?)""", rf"\g<1>{prefix}", header, count=1, flags=re.MULTILINE)
            text = "---\n" + header + sep + body
        if kind == "agents" and runtime["id"] == "opencode":
            # V2 skips agents with a tools array. Permissions are ordered, last match wins.
            header, sep, body = text[4:].partition("\n---")
            header = header.replace('tools: ["{{TOOL:read}}"]', """permission:
  "*": deny
  {{TOOL:read}}: allow""")
            text = "---\nmode: subagent\n" + header + sep + body
        out[path] = fill(text, runtime, flow["slots"])
    return out


def mcp_writes() -> list[str]:
    """MCP tools that shipped coexistence descriptors declare as writing: the write matcher must start uf for them."""
    from ultra_flow import coexist

    return sorted({t["name"] for d in coexist.validate([coexist.shipped()])[0].values() for t in d.get("write_mcp_tools", [])})


def claude_code(runtime: dict, flow: dict) -> dict[str, str]:
    hooks: dict[str, list] = {}
    for h in flow["hooks"]:
        if native_event(runtime, h["kind"]) not in runtime["hooks"]:
            continue
        cmd = {"type": "command", "command": "uf", "args": ["hook", runtime["id"], native_event(runtime, h["kind"])], "timeout": h["timeout"]}
        if h["fail_closed"]:
            cmd["onFailure"] = "block"
        tools = h.get("tools", [])
        names = "|".join([matcher(runtime, tools), *(mcp_writes() if "write" in tools else [])])
        hooks.setdefault(native_event(runtime, h["kind"]), []).append({"matcher": names, "hooks": [cmd]})
    return {
        ".claude-plugin/plugin.json": dump({"name": PLUGIN, "version": __version__, "description": "ultra_flow gates for Claude Code"}),
        **prompts(runtime, flow, "commands"),
        "hooks/hooks.json": dump({"hooks": hooks}),
    }


def gigacode(runtime: dict, flow: dict) -> dict[str, str]:
    hooks: dict[str, list] = {}
    for h in flow["hooks"]:
        event = native_event(runtime, h["kind"])
        if event not in runtime["hooks"]:
            continue
        if runtime["hook_form"] == "exec":
            names = matcher(runtime, h.get("tools", []))  # shell (profile deny_commands) and agent (S6 check) too
            if h.get("tools") and not names:
                continue
            cmd = {"type": "command", "command": "uf", "args": ["hook", runtime["id"], event], "timeout": h["timeout"]}
            if h["fail_closed"]:
                cmd["onFailure"] = "block"
            hooks.setdefault(event, []).append({"matcher": f"^({names})$" if names else "", "hooks": [cmd]})
            continue
        command = f"uf hook {runtime['id']} {event}"
        if h["fail_closed"]:
            command += " || exit 2"  # no onFailure here: a uf that cannot run exits non-zero, and only exit 2 blocks
        cmd = {"type": "command", "command": command, "timeout": h["timeout"] * 1000}
        hooks.setdefault(event, []).append({"matcher": matcher(runtime, h.get("tools", [])), "hooks": [cmd]})
    files = {"settings.json": dump({"hooks": hooks})}
    if runtime["id"] == "qwen-code":
        files.update(prompts(runtime, flow, "commands"))
    return files


def codex(runtime: dict, flow: dict) -> dict[str, str]:
    hooks: dict[str, list] = {}
    for h in flow["hooks"]:
        event = native_event(runtime, h["kind"])
        if event not in runtime["hooks"]:
            continue
        names = matcher(runtime, h.get("tools", []))  # shell (profile deny_commands) and agent (S6 check) too
        if h.get("tools") and not names:
            continue
        command = f"uf hook codex {event}"
        handler = {"type": "command", "command": command, "timeout": h["timeout"]}
        if h["fail_closed"]:
            handler["timeout"] = runtime["hook_timeout_seconds"]
            handler["command"] += " || exit 2"
            handler["commandWindows"] = command + "; if (-not $?) { exit 2 }"
        group = {"hooks": [handler]}
        if h.get("tools"):
            group["matcher"] = f"^({names})$"
        hooks.setdefault(event, []).append(group)
    out = {runtime["artifacts"]["hooks"]: dump({"hooks": hooks})}
    for path, text in prompts(runtime, flow, "agents").items():
        _, header, body = text.split("---", 2)
        name = Path(path).stem
        description = next(line.removeprefix("description: ") for line in header.splitlines() if line.startswith("description: "))
        agent_path = runtime["artifacts"]["agents"].replace("*", name)
        out[agent_path] = (f'name = "{name}"\ndescription = {json.dumps(description)}\n'
                           f'sandbox_mode = "read-only"\ndeveloper_instructions = {json.dumps(body.strip())}\n')
    return out


def opencode(runtime: dict, flow: dict) -> dict[str, str]:
    # Approval and auto commands require user-only expansion hooks.
    commands = {name: text for name, text in flow["commands"].items() if name not in ("approve.md", "auto.md")}
    files = prompts(runtime, {**flow, "commands": commands}, "commands")
    if not flow["hooks"]:
        return files
    js = Path(__file__).resolve().parents[3] / "shims/js"
    hooks = {h["kind"]: h for h in flow["hooks"] if h["kind"] != "pre_tool" or h["fail_closed"]}
    # every pre_tool hook: writes fail closed in the shim, shell (profile deny_commands) is best effort
    tools = [t for h in flow["hooks"] if h["kind"] == "pre_tool" for t in matcher(runtime, h["tools"]).split("|") if t]
    after = [t for t in matcher(runtime, hooks["post_tool"]["tools"]).split("|") if t]
    plugin = (js / "opencode.js").read_text(encoding="utf-8").replace("@TOOLS@", json.dumps(tools)).replace("@AFTER@", json.dumps(after))
    for key, kind in (("START", "session_start"), ("PROMPT", "prompt"), ("PRE", "pre_tool"), ("POST", "post_tool")):
        plugin = plugin.replace(f"@{key}@", str(hooks[kind]["timeout"] * 1000))
    return {
        runtime["artifacts"]["hooks"]: plugin,
        "plugins/ultra-flow/uf-shim.mjs": (js / "uf-shim.mjs").read_text(encoding="utf-8"),
        **files,
    }


def hermes(runtime: dict, flow: dict) -> dict[str, str]:
    hooks = {}
    for h in flow["hooks"]:
        if h["kind"] not in ("prompt", "pre_tool"):
            continue
        tools = [t for t in matcher(runtime, h.get("tools", [])).split("|") if t]
        entry = hooks.setdefault(native_event(runtime, h["kind"]), {"tools": [], "timeout": 0, "fail_closed": []})
        entry["tools"] += tools
        entry["timeout"] = max(entry["timeout"], h["timeout"])
        # fail_closed lists the tools a crash blocks; shell (profile deny_commands) is best effort
        entry["fail_closed"] += tools if h["fail_closed"] else []
    for entry in hooks.values():
        entry["fail_closed"] = entry["fail_closed"] or False
    return {
        "__init__.py": (SHIMS / "hermes/__init__.py").read_text(encoding="utf-8"),
        "plugin.yaml": f"name: {PLUGIN}\nversion: {__version__}\ndescription: Ultra Flow gates for Hermes Agent\n",
        "hooks.json": dump(hooks),
        **{f"skills/{Path(path).stem}/SKILL.md": text for path, text in prompts(runtime, flow, "commands").items()},
    }


def gemini(runtime: dict, flow: dict) -> dict[str, str]:
    layout = runtime["artifacts"]
    hooks: dict[str, list] = {}
    events = {kind: name for name, kind in dialects.get(runtime["dialect"]).KINDS.items() if name in runtime["hooks"]}
    for h in flow["hooks"]:
        if not (event := events.get(h["kind"])):
            continue
        command = f"uf hook {runtime['id']} {event}"
        if h["fail_closed"]:
            command += " || exit 2"
        handler = {"type": "command", "command": command, "timeout": h["timeout"] * 1000}
        group = {"hooks": [handler]}
        if h.get("tools"):
            if not (names := matcher(runtime, h["tools"])):
                continue
            group["matcher"] = f"^({names})$"
        hooks.setdefault(event, []).append(group)
    files = {
        layout["manifest"]: dump({"name": Path(layout["directory"]).name, "version": __version__}),
        layout["hooks"]: dump({"hooks": hooks}),
    }
    # Only ordinary prompts can be represented by Gemini custom commands.
    for path, text in prompts(runtime, flow, "commands").items():
        _, header, body = text.split("---", 2) if text.startswith("---") else ("", "", text)  # front matter is optional
        if "disable-model-invocation: true" in header:
            continue
        description = next((line.removeprefix("description: ") for line in header.splitlines() if line.startswith("description: ")), None)
        command = layout["commands"].replace("*", Path(path).stem)
        files[command] = (f"description = {json.dumps(description)}\n" if description else "") + f"prompt = {json.dumps(body.strip())}\n"
    return files


FORMATTERS = {"gemini": gemini, "codex": codex, "claude-code": claude_code, "gigacode": gigacode, "hermes": hermes, "opencode": opencode, "qwen-code": gigacode}


def load_flow(root: Path = FLOW) -> dict:
    flow = {"hooks": tomllib.loads((root / "hooks.toml").read_text(encoding="utf-8"))["hook"]}
    for directory in ("commands", "agents", "slots"):
        flow[directory] = {
            p.stem if directory == "slots" else p.name: p.read_text(encoding="utf-8")
            for p in sorted((root / directory).glob("*.md"))
        }
    flow["skills"] = {
        p.parent.name: p.read_text(encoding="utf-8") for p in sorted((root / "skills").glob("*/SKILL.md"))
    }
    return flow


def render_all(root: Path = FLOW) -> dict[str, dict[str, str]]:
    flow = load_flow(root)
    rendered = {}
    for rid, fmt in FORMATTERS.items():
        runtime = runtimes.load(rid)
        rendered[rid] = fmt(runtime, flow)
        if "agents" not in runtime.get("artifacts", {}):
            rendered[rid].update(prompts(runtime, flow, "agents"))
        rendered[rid].update(prompts(runtime, flow, "skills"))
        if rid in ("codex", "gigacode") and "help.md" in flow["commands"]:
            # These adapters expose prompts through skills instead of commands.
            help_skill = {"help": flow["commands"]["help.md"]}
            rendered[rid].update(prompts(runtime, {**flow, "skills": help_skill}, "skills"))
    return rendered


def adapters_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "adapters"


def drift(out: Path, rendered: dict[str, dict[str, str]]) -> list[str]:
    want = {f"{rid}/{rel}": text for rid, files in rendered.items() for rel, text in files.items()}
    have = {p.relative_to(out).as_posix() for rid in rendered for p in (out / rid).rglob("*") if p.is_file()}
    return sorted(rel for rel in want.keys() | have if rel not in want or rel not in have or (out / rel).read_bytes() != want[rel].encode())


def write(out: Path, rendered: dict[str, dict[str, str]]) -> None:
    for rel in drift(out, rendered):
        rid, _, name = rel.partition("/")
        path = out / rel
        if name in rendered[rid]:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(rendered[rid][name].encode())
        else:
            path.unlink()


def add(p) -> None:
    p.add_argument("--check", action="store_true", help="exit 1 listing files that differ from flow/")


def run(args) -> int:
    rendered, out = render_all(), adapters_dir()
    if args.check:
        diff = drift(out, rendered)
        for rel in diff:
            print(f"uf: {(out / rel).relative_to(out.parents[2]).as_posix()} differs from flow/; run uf build-adapters")
        return int(bool(diff))
    write(out, rendered)
    return 0
