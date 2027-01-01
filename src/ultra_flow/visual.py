"""The visual delta of a change: openspec/changes/<name>/visual.html checked by diagram-design, or Mermaid in design.md."""

import os
import re
import subprocess
import sys
from pathlib import Path

CHECKERS = ("self_check.py", "verify_geometry.py")  # both exit 1 on a finding
MERMAID = re.compile(r"(?m)^```mermaid[ \t]*$")
MARKER = re.compile(r"[ \t]*profile:[ \t]*([a-z0-9][a-z0-9-]{0,63})[ \t]*\n?")  # diagram-design's .diagram-design grammar


def plan_dir(root: Path, change: str) -> Path:
    return root / "openspec/changes" / change


def style(root: Path) -> str:
    """The saved diagram-design profile the project marker names, else "default": grooming never stops at the style gate."""
    marker = root / ".diagram-design"
    m = MARKER.fullmatch(marker.read_text(encoding="utf-8")) if marker.is_file() else None
    return m[1] if m else "default"


def scripts(root: Path) -> Path | None:
    """The diagram-design scripts folder: a project copy first, then the newest installed Claude Code plugin."""
    local = [root / d / "skills/diagram-design/scripts" for d in (".claude", ".agents")]
    cache = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "plugins/cache/diagram-design/diagram-design"
    installed = sorted(cache.glob("*/skills/diagram-design/scripts"),
                       key=lambda d: [int(n) for n in re.findall(r"\d+", d.parents[2].name)], reverse=True)
    return next((d for d in [*local, *installed] if all((d / c).is_file() for c in CHECKERS)), None)


def check(root: Path, change: str) -> dict:
    """A gate verdict plus `visual`, the line the change report shows."""
    folder = plan_dir(root, change)
    html = folder / "visual.html"
    if not html.is_file():
        design = folder / "design.md"
        if design.is_file() and MERMAID.search(design.read_text(encoding="utf-8")):
            return {"verdict": "pass", "visual": "unchecked (Mermaid fallback in design.md)"}
        return {"verdict": "pass", "visual": "none"}
    found = scripts(root)
    if found is None:
        return {"verdict": "pass", "visual": "unchecked (diagram-design is not installed)"}
    findings = []
    for name in CHECKERS:
        r = subprocess.run([sys.executable, str(found / name), str(html)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", check=False)
        if r.returncode:
            findings.append({"path": html.relative_to(root).as_posix(), "line": 0, "message": f"{name}: {(r.stdout + r.stderr).strip()}"})
    if findings:
        return {"verdict": "fail", "visual": "failed", "findings": findings,
                "reason": "uf: visual.html has diagram-design findings:\n" + "\n".join(f["message"] for f in findings),
                "next": "fix the diagram until self_check.py and verify_geometry.py report nothing"}
    return {"verdict": "pass", "visual": "checked (diagram-design)"}
