"""Extract SFC scripts with the project's Vue compiler, keeping source coordinates."""

import json
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

from ultra_flow.scan import code_lines, scan_file

EXTRACT = """
const {parse} = require('vue/compiler-sfc')
const {descriptor, errors} = parse(require('node:fs').readFileSync(0, 'utf8'))
if (errors.length) throw errors[0]
const blocks = [descriptor.script, descriptor.scriptSetup].filter(Boolean)
console.log(JSON.stringify(blocks.map(({content, loc, lang}) =>
  [loc.start.line, loc.start.column, content, lang])))
"""


def scan(path):
    result = subprocess.run(["node", "-e", EXTRACT], input=path.read_text(encoding="utf-8"),
                            capture_output=True, text=True, check=True)
    lines, comments = set(), []
    for line, column, content, lang in sorted(json.loads(result.stdout)):
        source = "\n" * (line - 1) + " " * (column - 1) + content
        script = path.with_suffix(".tsx" if lang in ("tsx", "jsx") else ".ts")
        lines.update(code_lines(script, source))
        comments.extend(asdict(item) for item in scan_file(script, source))
    return {"path": str(path), "b1": sorted(lines), "b11": comments}


try:
    paths = map(Path, json.load(sys.stdin)["paths"])
    reports = [scan(path) for path in paths if path.suffix == ".vue" and path.is_file()]
    print(json.dumps({"verdict": "pass", "context": "Vue template comments are not scanned.", "findings": reports}))
except (OSError, ValueError, subprocess.CalledProcessError) as exc:
    print(json.dumps({"verdict": "fail", "reason": getattr(exc, "stderr", None) or str(exc)}))
