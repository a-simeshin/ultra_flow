"""Look up a Markdown section in the installed documentation."""

import argparse
import re
import sys
from pathlib import Path

from ultra_flow import config

SITE = "https://a-simeshin.github.io/ultra_flow/"
DOCS = Path(__file__).with_name("docs")
if not DOCS.is_dir() and DOCS.parent.parent.name == "src":  # editable install
    DOCS = DOCS.parents[2] / "docs"


def add(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("topic", nargs="?", help="page title or heading")
    parser.add_argument("--lang", help="documentation language (en, ru, zh)")


def headings(lines: list[str]):
    fence = ""
    for i, line in enumerate(lines):
        if fence:
            if line.startswith(fence) and not line.rstrip(fence[0]).strip():
                fence = ""
        elif match := re.match(r"(`{3,}|~{3,})", line):
            fence = match[1]
        elif match := re.match(r"^(#{1,6})\s+(.+)", line):
            yield i, len(match[1]), match[2].strip()


def lookup(root: Path, topic: str) -> tuple[Path, str] | None:
    if not topic:
        index = root / "index.md"
        if index.is_file() and (intro := index.read_text(encoding="utf-8").strip()).strip("# "):
            return index, intro
        return None

    best = None
    for page in sorted(root.rglob("*.md")):
        lines = page.read_text(encoding="utf-8").splitlines()
        titles = list(headings(lines))
        for n, (start, level, title) in enumerate(titles):
            label = title.casefold().replace("`", "")
            if topic not in label:
                continue
            end = next((i for i, depth, _ in titles[n + 1:] if depth <= level), len(lines))
            section = page, "\n".join(lines[start:end]).strip()
            if label == topic:
                return section
            if best is None:
                best = section
    return best


def run(args: argparse.Namespace) -> int:
    try:
        lang = args.lang or config.load(None).get("language.chat", ("en", None))[0]
    except config.ConfigError as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
    topic = (args.topic or "").strip().casefold()
    for locale in ([lang, "en"] if lang in ("ru", "zh") else ["en"]):
        if result := lookup(DOCS / locale, topic):
            page, section = result
            path = page.relative_to(DOCS if locale != "en" else DOCS / "en").with_suffix("")
            if path.name == "index":
                path = path.parent
            print(section, SITE + "".join(f"{part}/" for part in path.parts), sep="\n\n")
            return 0
    print(f"uf: no documentation found for {args.topic!r}", file=sys.stderr)
    return 1
