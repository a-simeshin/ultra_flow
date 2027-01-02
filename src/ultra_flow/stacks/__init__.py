"""pack.toml and stack.toml contracts: one schema for validation, merging and the reference doc."""

import argparse
import json
import sys
import tomllib
from pathlib import Path

STR, BOOL, STRS, CMD = "string", "boolean", "list of strings", "command (string or list of strings)"
COMMANDS = ("bootstrap", "format", "lint", "typecheck", "audit")

PACK = {
    "name": (STR, "Pack name, as installed by uf pack."),
    "version": (STR, "Pack version."),
    "requires_uf": (STR, "uf version range the pack works with, such as >=0.1,<0.2."),
    "kind": (STR, "One of language, framework, addon."),
    "base": (STR, "For a framework pack: the language pack it sits on."),
    "profiles": (STRS, "Profiles the pack provides."),
}
PROVIDER = {
    "wheel": (STR, "Python distribution to import or build from source."),
    "command": (CMD, "Tool or project command. With a wrapper, supply only its arguments as a list."),
    "wrapper": (STR, "Project executable relative to the stack root, such as mvnw."),
    "config": (STR, "Build file relative to the stack root."),
    "plugin": (STR, "Literal marker required in the build file."),
    "fragment": (STR, "Configuration to propose as a separate approved change."),
    "format": (STR, "junit or json for common results. Other formats use the exit code and retain the log."),
    "report": (STR, "Report path relative to the working directory. Defaults to command output."),
    "fix": (STR, "Command to restore a missing tool."),
}
STACK = {
    "providers": {"<check>": PROVIDER},
    "detect": {"markers": (STRS, "Files whose presence marks the stack, such as pyproject.toml."),
               "dependencies": (STRS, "Dependency names that mark the stack.")},
    "commands": {**{c: (CMD, f"The {c} command.") for c in COMMANDS},
                 "check": {"fast": (CMD, "The fast check run after each task."), "full": (CMD, "The full check run before done.")},
                 "test": (CMD, "The test command."),
                 "junit": (BOOL, "The test command writes JUnit XML."),
                 "converter": (CMD, "A command printing the common check result JSON instead of JUnit XML."),
                 "windows": {**{c: (CMD, f"Windows variant of {c}, such as mvnw.cmd.") for c in (*COMMANDS, "test")},
                             "check": {"fast": (CMD, "Windows variant of check.fast."), "full": (CMD, "Windows variant of check.full.")}}},
    "paths": {"tests": (STRS, "Globs of test files."), "generated": (STRS, "Globs of generated files."),
              "lockfiles": (STRS, "Lockfile names."),
              "lockfile_patterns": (STRS, "Lockfile name and literal line template, such as `deps.lock:{name}=={version}`.")},
    "grammar": {"package": (STR, "tree-sitter grammar package."), "comments": (STRS, "Comment markers, such as //.")},
    "tokens": ({"rules": "list of {id, pattern, in}", "override": BOOL}, "Test anti-pattern token groups: `[tokens.<group>]`."),
    "validators": (STRS, "Module ids run as validators."),
    "knowledge": (STR, "Knowledge directory, relative to the stack directory."),
    "versions": (STR, "Supported version range of the language or framework."),
    "extends": (STR, "The pack a project stack extends. On export this must match the framework base."),
}
KINDS = ("language", "framework", "addon")
IN = ("code", "string")


def _type_ok(kind: str, value: object) -> bool:
    strs = isinstance(value, list) and all(isinstance(v, str) for v in value)
    return {STR: isinstance(value, str), BOOL: isinstance(value, bool), STRS: strs,
            CMD: isinstance(value, str) and bool(value.strip()) or (strs and bool(value))}[kind]


def _check(data: dict, spec: dict, at: str) -> list[str]:
    problems = []
    for key, value in data.items():
        field = f"{at}{key}"
        if key not in spec:
            problems.append(f"{field}: unknown field")
        elif key == "providers" and not at and isinstance(value, dict):
            for name, provider in value.items():
                field = f"providers.{name}"
                if not isinstance(provider, dict):
                    problems.append(f"{field}: expected a table")
                    continue
                problems += _check(provider, PROVIDER, f"{field}.")
                if not (provider.get("wheel") or provider.get("command")):
                    problems.append(f"{field}: expected wheel or command")
                if "wrapper" in provider and not isinstance(provider.get("command"), list):
                    problems.append(f"{field}.command: expected a list of wrapper arguments")
                if "plugin" in provider and not all(provider.get(k) for k in ("config", "fragment")):
                    problems.append(f"{field}.plugin: expected config and fragment")
                for k in ("config", "wrapper", "report"):
                    if isinstance(path := provider.get(k), str) and (Path(path).anchor or ".." in Path(path).parts):
                        problems.append(f"{field}.{k}: expected a relative path")
        elif isinstance(spec[key], dict):
            problems += _check(value, spec[key], f"{field}.") if isinstance(value, dict) else [f"{field}: expected a table"]
        elif key == "tokens" and not at:
            problems += _tokens(value)
        elif not _type_ok(spec[key][0], value):
            problems.append(f"{field}: expected {spec[key][0]}")
    return problems


def _tokens(value: object) -> list[str]:
    if not isinstance(value, dict):
        return ["tokens: expected a table of groups"]
    problems = []
    for group, section in value.items():
        at = f"tokens.{group}"
        if not isinstance(section, dict) or not isinstance(section.get("rules"), list):
            problems.append(f"{at}.rules: expected a list")
            continue
        if not isinstance(section.get("override", False), bool):
            problems.append(f"{at}.override: expected boolean")
        for i, rule in enumerate(section["rules"]):
            ok = isinstance(rule, dict) and all(isinstance(rule.get(k), str) and rule[k] for k in ("id", "pattern"))
            if not ok or rule.get("in", "code") not in IN:
                problems.append(f"{at}.rules[{i}]: expected {{id, pattern, in = code|string}}")
    return problems


def check_pack(data: dict) -> list[str]:
    problems = _check(data, PACK, "")
    problems += [f"{k}: required" for k in ("name", "version", "kind") if k not in data]
    if data.get("kind") not in (None, *KINDS):
        problems.append(f"kind: one of {', '.join(KINDS)}")
    if data.get("kind") == "framework" and "base" not in data:
        problems.append("base: required for a framework pack")
    return problems


def check_stack(data: dict, directory: Path, project: bool = False, base: str | None = None) -> list[str]:
    problems = _check(data, STACK, "")
    if "extends" in data and not (project or base and base == data["extends"]):
        problems.append("extends: only project stacks and exports with a matching framework base may extend a pack")
    if isinstance(data.get("knowledge"), str) and not (directory / data["knowledge"]).is_dir():
        problems.append(f"knowledge: {data['knowledge']} is not a directory")
    return problems


def _read(path: Path) -> dict:
    with path.open("rb") as f:
        return tomllib.load(f)


def check(directory: Path) -> list[str]:
    """Validate pack.toml and stack.toml in a directory; problems name the file and the field."""
    pack, stack = directory / "pack.toml", directory / "stack.toml"
    if not pack.is_file() and not stack.is_file():
        return [f"{directory}: no pack.toml or stack.toml"]
    problems = []
    base = None
    for path in (pack, stack):
        if path.is_file():
            try:
                data = _read(path)
                if path == pack:
                    errors = check_pack(data)
                    base = data.get("base") if data.get("kind") == "framework" else None
                else:
                    errors = check_stack(data, directory, project=not pack.is_file(), base=base)
                problems += [f"{path.name}: {p}" for p in errors]
            except tomllib.TOMLDecodeError as exc:
                problems.append(f"{path.name}: {exc}")
    return problems


def merge(base: dict, layer: dict, *, commands: bool = False) -> dict:
    """Layer over base: tables merge by key and lists extend, except command argv lists replace as a unit."""
    out = dict(base)
    for key, value in layer.items():
        old = out.get(key)
        if isinstance(value, dict) and value.get("override") is True and "rules" in value:
            out[key] = {k: v for k, v in value.items() if k != "override"}
        elif key == "providers" and isinstance(old, dict):
            out[key] = old | value  # A replacement command owns its entire detection and report contract.
        elif isinstance(value, dict) and isinstance(old, dict):
            out[key] = merge(old, value, commands=commands or key == "commands")
        elif not commands and isinstance(value, list) and isinstance(old, list):
            out[key] = old + [v for v in value if v not in old]
        else:
            out[key] = value
    return out


def load(*directories: Path) -> dict:
    """The effective stack: language, then framework, then project layers, each a directory with stack.toml."""
    effective: dict = {}
    for directory in directories:
        data = _read(directory / "stack.toml")
        data.pop("extends", None)
        effective = merge(effective, data)
    return effective


def schema_markdown() -> str:
    lines = ["# Pack and stack reference", "", "Generated by `uf stack schema --markdown`.", "",
             "## pack.toml", "", "| Field | Type | Meaning |", "| --- | --- | --- |"]
    lines += [f"| `{k}` | {t} | {m} |" for k, (t, m) in PACK.items()]
    lines += ["", "## stack.toml", ""]
    return "\n".join(lines) + "\n" + stack_markdown()


def stack_markdown() -> str:
    lines = ["| Field | Type | Meaning |", "| --- | --- | --- |"]

    def rows(spec: dict, at: str) -> None:
        for key, value in spec.items():
            if isinstance(value, dict):
                rows(value, f"{at}{key}.")
            else:
                kind = value[0] if isinstance(value[0], str) else "table of {rules, override}"
                lines.append(f"| `{at}{key}` | {kind} | {value[1]} |")

    rows(STACK, "")
    lines += ["", "## Check providers", "",
              "Each table names the check it covers. A project table replaces the whole pack entry for that check.",
              "The grammar check defaults to `grammar.package`. A tool can also serve as a fallback for a missing wheel.",
              "", "```toml", "[providers.lint]", 'wrapper = "mvnw"', 'command = ["-q", "checkstyle:check"]',
              'config = "pom.xml"', 'plugin = "maven-checkstyle-plugin"',
              'fragment = "<plugin><artifactId>maven-checkstyle-plugin</artifactId></plugin>"', "```", "",
              "Run `uf config list` to see the selected provider and `uf doctor` to test project commands on copies",
              "of the failing and passing fixtures. Use `uf doctor --stack <directory>` only for a trusted local pack.",
              "It can build a missing provider from source in a temporary directory."]
    return "\n".join(lines) + "\n"


def add(p: argparse.ArgumentParser) -> None:
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("detect", help="find stacks by directory").add_argument("--json", action="store_true")
    sub.add_parser("for", help="show stacks and commands for a changed file").add_argument("file")
    sub.add_parser("check", help="validate pack.toml and stack.toml in a directory").add_argument("dir")
    sub.add_parser("schema", help="print the reference").add_argument("--markdown", action="store_true", required=True)


def run(args: argparse.Namespace) -> int:
    if args.action in ("detect", "for"):
        from ultra_flow import project
        from ultra_flow.stacks.detect import catalog_for, detect, for_file

        root = Path(args.project).resolve()
        p = project.find(root) or project.Project(root, root / project.STATE)
        try:
            catalog = catalog_for(p.state)
            if args.action == "for":
                print(json.dumps(for_file(p, catalog, args.file)))
            else:
                result = detect(p, catalog)
                if args.json:
                    print(json.dumps(result))
                else:
                    for path, names in result.items():
                        print(f"{path}: {', '.join(names)}")
            return 0
        except (OSError, ValueError) as exc:
            print(f"uf: {exc}", file=sys.stderr)
            return 1
    if args.action == "schema":
        print(schema_markdown(), end="")
        return 0
    problems = check(Path(args.dir))
    for problem in problems:
        print(f"uf: {problem}", file=sys.stderr)
    if not problems:
        print(f"{args.dir}: ok")
    return int(bool(problems))
