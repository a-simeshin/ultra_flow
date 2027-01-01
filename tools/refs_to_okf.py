"""Convert the frozen origin/v1 stack references from the repository root.

refs_en.txt groups English edits under "@ topic title". Line numbers are
one-based within each trimmed section at d3886ab, including blank lines.
"""

import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

SOURCES = ("java-patterns", "java-testing", "python-patterns", "python-testing", "react-patterns")
SECTION = re.compile(r"<!-- section:([\w-]+) tags=([\w,-]+) -->(.*?)<!-- /section:\1 -->", re.DOTALL)


def english_edits():
    titles = {}
    edits = defaultdict(dict)
    for line in Path(__file__).with_name("refs_en.txt").read_text(encoding="utf-8").splitlines():
        key, value = line.split(" ", 1)
        if key == "@":
            topic, title = value.split(" ", 1)
            titles[topic] = title
        else:
            edits[topic][int(key)] = value
    return titles, edits


def main():
    titles, edits = english_edits()
    dictionary = Path("src/ultra_flow/bundle/knowledge/tags.md").read_text(encoding="utf-8")
    stacks = defaultdict(set)
    for source in SOURCES:
        stack = source.split("-")[0]
        folder = Path(f"packs/uf-{stack}/knowledge")
        folder.mkdir(parents=True, exist_ok=True)
        text = subprocess.check_output(["git", "show", f"origin/v1:.claude/refs/{source}.md"], encoding="utf-8")
        counts = Counter()
        for name, labels, body in SECTION.findall(text):
            counts[name] += 1
            suffix = f"-{counts[name]}" if counts[name] > 1 else ""
            topic = f"{source}-{name}{suffix}"
            tags = [stack, *labels.split(",")]
            stacks[stack].update(tags)
            header = (
                f'---\ntype: Reference\ntitle: "{titles[topic]}"\ntopic: {topic}\n'
                f"version: 1\ntags: [{', '.join(tags)}]\n---\n"
            )
            lines = body.strip().splitlines()
            for number, replacement in edits[topic].items():
                lines[number - 1] = replacement
            body = "\n".join(line.rstrip() for line in lines).replace(" \u2014 ", ": ").replace("\u2014", ",")
            if re.search(r"[\u0400-\u04ff]", body):
                raise ValueError(f"Missing English translation in {topic}")
            (folder / f"{topic}.md").write_text(header + body + "\n", encoding="utf-8")
        if counts.total() != text.count("<!-- section:"):
            raise ValueError(f"Unmatched section in {source}")

    for stack, tags in stacks.items():
        lines = [line for line in dictionary.splitlines() if not line.startswith("- ") or line[2:].partition(":")[0] in tags]
        Path(f"packs/uf-{stack}/tags.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
