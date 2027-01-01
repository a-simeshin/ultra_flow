import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "dev" / "knowledge_review.py"
SOURCE = {"url": "https://example.org/a", "title": "A", "checked": "2027-01-01"}


def review(tmp_path, name, verdicts):
    pages = [{"page": f"/w/packs/uf-x/knowledge/{page}.md", "verdict": verdict, "lens": "paraphrase" if verdict == "refuted" else "none",
              "reason": f"{name} on {page}", "sources": [SOURCE]} for page, verdict in verdicts.items()]
    path = tmp_path / f"{name}.json"
    path.write_text(json.dumps({"reviewer": name, "checked": "2027-01-01", "pages": pages}))
    return str(path)


def test_majority_decides_and_rewrites_close_refuted_pages(tmp_path):
    reviews = [review(tmp_path, "r1", {"a": "refuted", "b": "refuted"}),
               review(tmp_path, "r2", {"a": "refuted", "b": "survives"}),
               review(tmp_path, "r3", {"a": "survives", "b": "survives"})]
    rewrites = tmp_path / "w.json"
    rewrites.write_text(json.dumps([{"page": "packs/uf-x/knowledge/a.md", "action": "rewritten", "practices": []}]))
    out = subprocess.check_output([sys.executable, SCRIPT, "--reviews", *reviews, "--rewrites", str(rewrites)], text=True)
    rows = {line.split("|")[1].strip(): line for line in out.splitlines() if line.startswith("| `")}
    assert "| 2/3 | refuted (paraphrase) | rewritten |" in rows["`a.md`"]
    assert "| 1/3 | survives | kept | r2 on b |" in rows["`b.md`"]
