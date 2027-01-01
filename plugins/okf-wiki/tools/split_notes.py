"""Split each `## ` section of knowledge/<project>-notes.md into its own OKF page.

knowledge/<project>-notes.md becomes an index that keeps its front matter and
preamble and links the pages knowledge/<project>/<slug>.md. Each page inherits
the file's type and tags and carries its heading as the title. The script checks
section and page counts, a hash of the normalised section text and the
okf_reindex validator, which also reports links that no longer resolve.
"""

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

from okf_reindex import LINK, page, reindex


def sections(body):
    """Return the preamble and (heading, text) pairs; `## ` inside code fences does not split."""
    preamble, found, fence = [], [], None
    for line in body.splitlines(keepends=True):
        if match := re.match(r"(`{3,}|~{3,})", line):
            if fence is None:
                fence = match[1][0]
            elif match[1][0] == fence:
                fence = None
        if fence is None and line.startswith("## "):
            found.append([line[3:].strip(), ""])
        elif found:
            found[-1][1] += line
        else:
            preamble.append(line)
    return "".join(preamble), [tuple(item) for item in found]


def absolute(base, path, text):
    """Rewrite local links as base-root links, so text compares and moves across directories."""

    def replace(match):
        url = match[1]
        if not url or re.match(r"([a-zA-Z][\w+.-]*:|//|[?#])", url):
            return match[0]
        name = re.split("[?#]", url, maxsplit=1)[0]
        target = Path(os.path.normpath(base / name.lstrip("/") if name.startswith("/") else path.parent / name))
        if not target.is_relative_to(base):
            return match[0]
        return "](/" + target.relative_to(base).as_posix() + url[len(name):]

    return LINK.sub(replace, text)


def digest(base, items):
    """Hash (path, heading, text) items after link normalisation and whitespace trimming."""
    joined = "\n\n".join(f"{heading}\n{absolute(base, path, text).strip()}" for path, heading, text in items)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()


def slug(heading, taken):
    name = re.sub(r"[^\w]+", "-", heading.lower()).strip("-_") or "section"
    candidate, number = name, 2
    while candidate in taken:
        candidate, number = f"{name}-{number}", number + 1
    taken.add(candidate)
    return candidate


def plan(base):
    """Return one migration per notes file that still has sections."""
    migrations = []
    for notes in sorted((base / "knowledge").glob("*-notes.md")):
        text = notes.read_text(encoding="utf-8")
        fields, body = page(text)
        preamble, found = sections(body)
        if not found:
            continue
        folder = notes.with_name(notes.name.removesuffix("-notes.md"))
        taken = {"index"}  # okf_reindex owns index.md in every category
        pages = [(folder / f"{slug(heading, taken)}.md", heading, content) for heading, content in found]
        migrations.append((notes, text.removesuffix(body), preamble, fields, pages))
    return migrations


def write(base, migration):
    notes, front, preamble, fields, pages = migration
    tags = ", ".join(fields.get("tags", []))
    links = []
    pages[0][0].parent.mkdir(exist_ok=True)
    for path, heading, content in pages:
        meta = f"type: {fields.get('type') or 'Note'}\ntitle: {json.dumps(heading, ensure_ascii=False)}\n"
        meta += f"tags: [{tags}]\n" if tags else ""
        body = absolute(base, notes, content)
        path.write_text(f"---\n{meta}---\n# {heading}\n{body}", encoding="utf-8")
        links.append(f"- [{heading}]({path.parent.name}/{path.name})")
    notes.write_text(front + preamble.rstrip("\n") + "\n\n" + "\n".join(links) + "\n", encoding="utf-8")


def written(path):
    """Read a page back as (heading, text) for the after-migration hash."""
    body = page(path.read_text(encoding="utf-8"))[1]
    heading, _, content = body.partition("\n")
    return path, heading.removeprefix("# ").strip(), content


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--dry-run", action="store_true", help="Report the plan and checks, write nothing")
    args = parser.parse_args()
    base = args.base.expanduser().resolve()
    migrations = plan(base)
    conflicts = [path for *_, pages in migrations for path, _, _ in pages if path.exists()]
    for path in conflicts:
        print(f"{path.relative_to(base).as_posix()}: already exists")
    if conflicts:
        return 1
    hashes = []
    for notes, _, _, _, pages in migrations:
        hashes.append(digest(base, [(notes, heading, text) for _, heading, text in pages]))
        print(f"{notes.relative_to(base).as_posix()}: {len(pages)} sections, sha256 {hashes[-1]}")
        for path, _, _ in pages:
            print(f"  -> {path.relative_to(base).as_posix()}")
    if args.dry_run or not migrations:
        return 0
    for migration in migrations:
        write(base, migration)
    problems = reindex(base)
    for (notes, _, _, _, pages), before in zip(migrations, hashes):
        after = [written(path) for path, _, _ in pages if path.is_file()]
        if len(after) != len(pages) or digest(base, after) != before:
            problems.append(f"{notes.relative_to(base).as_posix()}: {len(after)} pages, sha256 {digest(base, after)}")
    for problem in problems:
        print(problem)
    print(f"problems: {len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
