"""Rebuild OKF category indexes and publish only a validated knowledge base."""

import argparse
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from urllib.parse import quote, unquote


def configured_base():
    default = Path.home() / ".config"
    if sys.platform == "win32":
        default = Path(os.environ.get("APPDATA", Path.home() / "AppData/Roaming"))
    config = Path(os.environ.get("XDG_CONFIG_HOME") or default) / "ultra_flow/config.toml"
    with config.open("rb") as stream:
        value = tomllib.load(stream).get("okf_path")
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing okf_path in {config}")
    return Path(value)


def scalar(value):
    return value.strip().strip("'\"")


def page(text):
    """Read the flat OKF fields we use, ignoring unrelated producer metadata."""
    match = re.match(r"---[ \t]*\n(.*?)^---[ \t]*(?:\n|$)", text, re.MULTILINE | re.DOTALL)
    if not match:
        return {}, text
    fields = {}
    key = None
    for line in match[1].splitlines():
        line = re.sub(r"\s+#.*$", "", line).rstrip()
        if not line or line.startswith("#"):
            continue
        if key in ("tags", "aliases") and line.lstrip().startswith("- "):
            fields[key].append(scalar(line.lstrip()[2:]))
        elif not line[0].isspace():
            key, _, value = line.partition(":")
            if key in ("tags", "aliases"):
                fields[key] = [scalar(v) for v in value.strip().strip("[]").split(",") if v.strip()]
            else:
                fields[key] = scalar(value)
        elif key == "aliases" and ":" in line:
            fields[key].append(scalar(line.partition(":")[0]))
    return fields, text[match.end():]


def dictionary(fields, body):
    known = set()
    aliases = set(fields.get("aliases", []))
    section = known
    for line in body.splitlines():
        if line.startswith("#") or line.strip().lower() == "aliases:":
            section = aliases if line.strip("# :").lower() == "aliases" else known
        elif entry := re.fullmatch(r"-\s+([^\s:]+):\s+\S.*", line):
            section.add(entry[1])
    return known, aliases


# Leave code examples, external URLs and same-page anchors intact.
LINK = re.compile(r"^`{3}.*?^`{3}.*?$|^~~~.*?^~~~.*?$|`[^`\n]*`|\]\(([^\s)]+)", re.MULTILINE | re.DOTALL)


def normalize(base, path, text, problems):
    def replace(match):
        url = match[1]
        if not url or re.match(r"([a-zA-Z][\w+.-]*:|//|[?#])", url):
            return match[0]
        name = re.split("[?#]", url, maxsplit=1)[0]
        local = unquote(name).replace("\\", "/")
        target = ((base if local.startswith("/") else path.parent) / local.lstrip("/")).resolve()
        if target.is_relative_to(base):
            if target.is_dir():
                target /= "index.md"
            elif not target.suffix and not target.exists():
                target = target.with_suffix(".md")
            if target.is_file() and target.resolve().is_relative_to(base):
                relative = Path(os.path.relpath(target, path.parent)).as_posix()
                return "](" + quote(relative, safe="/-._~") + url[len(name):]
        problems.append(f"{path.relative_to(base)}: broken link {url}")
        return match[0]

    return LINK.sub(replace, text)


def reindex(base):
    problems = []
    pages = {}
    categories = {}
    for path in sorted(base.rglob("*.md")):
        if path.is_symlink() or any(part.startswith(".") for part in path.relative_to(base).parts):
            continue
        if path.name == "index.md":
            if path.parent != base:
                categories.setdefault(path.parent, [])
            continue
        text = path.read_text(encoding="utf-8")
        fields, body = page(text)
        pages[path] = fields, body, text
        if path.parent != base:
            heading = re.search(r"^# (.+)$", body, re.MULTILINE)
            title = fields.get("title") or (heading[1] if heading else path.stem)
            categories.setdefault(path.parent, []).append(f"- [{title}]({quote(path.name)}): {fields.get('type', '')}")

    tags = base / "tags.md"
    if tags not in pages:
        problems.append("Missing tags.md")
        return problems
    known, aliases = dictionary(*pages[tags][:2])
    for folder, entries in categories.items():
        index = folder / "index.md"
        if index.is_symlink():
            problems.append(f"Cannot replace symlink {index.relative_to(base)}")
            continue
        index.write_text(f"# {folder.name}\n\n" + "\n".join(entries) + "\n", encoding="utf-8")

    for path, (fields, body, text) in pages.items():
        if not fields.get("type"):
            problems.append(f"{path.relative_to(base)}: missing type")
        for tag in fields.get("tags", []):
            if tag in aliases or tag not in known:
                reason = "alias" if tag in aliases else "unknown tag"
                problems.append(f"{path.relative_to(base)}: {reason} {tag}")
        normalized = normalize(base, path, body, problems)
        if normalized != body:
            path.write_text(text.removesuffix(body) + normalized, encoding="utf-8")
    return problems


def publish(base):
    if not (base / ".git").exists():
        return 0

    def git(*args):
        return subprocess.run(["git", *args], cwd=base, check=True, stdout=subprocess.PIPE, text=True).stdout.strip()

    remotes = git("remote").splitlines()
    if not remotes:
        return 0
    remote = "origin" if "origin" in remotes else remotes[0]
    if git("status", "--porcelain", "--", "*.md"):
        git("add", "-A", "--", "*.md")
        git("commit", "--only", "-m", "Update OKF pages and category indexes", "--", "*.md")
    # Retry a previous push even when the working tree is already clean.
    return 0 if subprocess.run(["git", "push", remote, "HEAD"], check=False, cwd=base).returncode == 0 else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", nargs="?", type=Path, help="Defaults to okf_path in the uf user config")
    parser.add_argument("--no-push", action="store_true", help="Skip both commit and push")
    args = parser.parse_args()
    try:
        base = (args.base or configured_base()).expanduser().resolve()
        problems = reindex(base)
        for problem in problems:
            print(problem)
        print(f"problems: {len(problems)}")
        if problems:
            return 1
        return 0 if args.no_push else publish(base)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
