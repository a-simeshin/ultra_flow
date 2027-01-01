"""Aggregate knowledge-review JSON (dev/knowledge-review.md) into the per-pack tables of docs/knowledge-review.md.

python3 dev/knowledge_review.py --reviews R1.json R2.json ... [--rewrites W1.json ...] > table.md

A page is refuted when a majority of its reviewers refuted it. Rewrite files list what happened to refuted pages.
"""

import argparse
import collections
import json
import re
from pathlib import Path


def _page(path: str) -> str:
    return path[path.index("packs/"):] if "packs/" in path else path


def _cell(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").replace("|", "/").strip()


def _sources(items: list[dict], limit: int = 3) -> str:
    seen = {}
    for s in items:
        seen.setdefault(s["url"], f"[{_cell(s.get('title') or s['url'])}]({s['url']}) ({s.get('checked', '')})")
    return "<br>".join(list(seen.values())[:limit])


def table(reviews: list[dict], rewrites: list[dict]) -> str:
    votes = collections.defaultdict(list)
    for review in reviews:
        for entry in review["pages"]:
            votes[_page(entry["page"])].append(entry)
    outcome = {_page(w["page"]): w for w in rewrites}
    packs = collections.defaultdict(list)
    for page, entries in sorted(votes.items()):
        refuted = [e for e in entries if e["verdict"] == "refuted"]
        majority = len(refuted) * 2 > len(entries)
        chosen = refuted if majority else [e for e in entries if e["verdict"] != "refuted"]
        lens = collections.Counter(e["lens"] for e in refuted).most_common(1)[0][0] if majority else "none"
        done = outcome.get(page)
        action = done["action"] if done else ("kept" if not majority else "OPEN")
        sources = ([s for p in done.get("practices", []) for s in p.get("sources", [])] if done
                   else [s for e in chosen for s in e.get("sources", [])])
        verdict = f"refuted ({lens})" if majority else "survives"
        packs[page.split("/")[1]].append(f"| `{Path(page).name}` | {len(refuted)}/{len(entries)} | {verdict} | "
                                         f"{_cell(action)} | {_cell(chosen[0]['reason'])} | {_sources(sources)} |")
    out = []
    for pack, rows in packs.items():
        out += [f"### {pack}", "", "| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |",
                "|---|---|---|---|---|---|", *rows, ""]
    return "\n".join(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviews", nargs="+", required=True)
    parser.add_argument("--rewrites", nargs="*", default=[])
    args = parser.parse_args()
    rewrites = [row for path in args.rewrites for row in json.loads(Path(path).read_text(encoding="utf-8"))]
    print(table([json.loads(Path(p).read_text(encoding="utf-8")) for p in args.reviews], rewrites))
