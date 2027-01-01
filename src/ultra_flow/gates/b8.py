"""B8: added comments hold no commented-out code and no TODO without an issue link."""

import ast
import re
from pathlib import Path

from ultra_flow import project, scan
from ultra_flow.gates import evaluate_principle, size
from ultra_flow.principles import config as principles
from ultra_flow.scan import diff, treesitter

MARKER = re.compile(r"\b(TODO|FIXME|XXX|HACK)\b")
LINK = re.compile(r"#\d+\b|\b[A-Z][A-Z0-9]*-\d+\b|\bhttps?://\S+")
CODE_NODES = {"call_expression", "method_invocation", "assignment_expression", "assignment_statement",
              "assignment", "short_var_declaration", "augmented_assignment_expression", ";", "="}


def _code(text: str, suffix: str) -> bool:
    if suffix in scan.PYTHON:
        try:
            body = ast.parse(text).body
        except (SyntaxError, ValueError, RecursionError):
            return False
        if len(body) == 1 and isinstance(body[0], ast.Expr):
            return not (isinstance(body[0].value, ast.Name) or re.fullmatch(r"[a-zA-Z]+(?: +[a-zA-Z]+)+", text))
        return bool(body)
    root = treesitter.parse(text.encode(), suffix)
    if root.has_error:
        return False
    stack = [root]
    while stack:
        node = stack.pop()
        if node.type in CODE_NODES:
            return True
        stack.extend(node.children)
    return False


def _findings(path: Path, added: set[int] | None, markers, covered):
    if path.suffix not in scan.PYTHON and path.suffix not in treesitter.LANGUAGES:
        return
    if path.is_symlink() or not path.is_file():
        return
    source = path.read_text(encoding="utf-8", errors="replace")
    if "\0" in source:
        return
    for item in scan.scan_file(path, source, include_markers=True) or ():
        if item.kind in {"directive", "docstring", "string_statement"}:
            continue
        parts = []
        for line, raw in enumerate(item.text.split("\n"), item.line):
            if added is not None and line not in added:
                continue
            text = raw.strip().removesuffix("*/").lstrip("#/*! ").strip()
            if allowed := scan.marker(text, markers):
                if not LINK.search(item.text):
                    yield line, f"{allowed} without an issue link"
            elif covered:
                continue
            elif marker := MARKER.search(text):
                if not LINK.search(item.text):
                    yield line, f"{marker[0]} without an issue link"
            elif text:
                parts.append((line, text))
        if parts and _code("\n".join(text for _, text in parts), path.suffix):
            yield parts[0][0], "commented-out code"


def _covered(settings: dict) -> bool:
    entry = settings.get("principles", {}).get("B11", {})
    return entry.get("enabled", False) and entry.get("mode") != "off"


def check(root: Path, contract: dict, settings: dict) -> dict:
    markers = settings.get("b11", {}).get("allow_markers", [])
    covered = _covered(settings)
    if covered and not markers:
        return {"verdict": "pass", "reason": "B8 covered by B11"}
    base = contract.get("base_sha") or size.default_base(root)
    added = diff.added_lines(root, base, None)
    findings = []
    for path in sorted(added.keys() | diff.untracked_files(root)):
        numbers = set(added[path]) if path in added else None
        for line, message in _findings(root / path, numbers, markers, covered):
            findings.append({"path": path, "line": line, "message": message})
    if not findings:
        return {"verdict": "pass"}
    reason = ", ".join(f"{f['path']}:{f['line']} {f['message']}" for f in findings)
    return {"verdict": "fail", "action": "ESCALATE", "reason": f"B8 {reason}", "findings": findings}


def evaluate(p: project.Project, name: str, contract: dict) -> dict | None:
    """A failing verdict, the covered-by-B11 note, or None."""
    settings = principles.read(p.state)
    if _covered(settings) and not settings.get("b11", {}).get("allow_markers"):
        return {"verdict": "pass", "reason": "B8 covered by B11"}
    return evaluate_principle(p, name, "b8", lambda settings: check(p.root, contract, settings))
