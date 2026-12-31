"""Python comments, docstrings and bare string statements, found with tokenize and ast."""

import ast
import tokenize
from dataclasses import dataclass
from io import StringIO


@dataclass(frozen=True)
class Finding:
    line: int
    col: int
    kind: str
    text: str


def _tokens(source):
    try:
        for token in tokenize.generate_tokens(StringIO(source).readline):
            if token.type == tokenize.ERRORTOKEN:
                break
            if token.type == tokenize.COMMENT:
                yield token
    except (tokenize.TokenError, SyntaxError):
        return


def _directives(tokens):
    allowed = set()
    block = []
    for token in tokens:
        line, col = token.start
        text = token.string.rstrip()
        if block and (col or line != block[-1] + 1 or not (text == "#" or text.startswith("# "))):
            block = []
        if not col and text == "# /// script":
            block = [line]
        elif block:
            block.append(line)
            if text == "# ///":
                allowed.update(block)
                block = []
        if (line == 1 and col == 0 and text.startswith("#!")) or (
            line <= 2 and not token.line[:col].strip() and text.startswith("# -*- coding")
        ):
            allowed.add(line)
        for prefix in ("# type: ignore", "# noqa", "# pragma: no cover"):
            if text.startswith(prefix) and text[len(prefix):][:1] in " :[":
                allowed.add(line)
    return allowed


def _strings(source):
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return
    scopes = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    docs = {node.body[0] for node in ast.walk(tree) if isinstance(node, scopes) and node.body}
    for node in ast.walk(tree):
        if (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)):
            yield node, "docstring" if node in docs else "string_statement"


def comments(source: str, *, license_header="") -> list[Finding]:
    source = source.replace("\r\n", "\n").replace("\r", "\n")
    lines = source.split("\n")
    tokens = list(_tokens(source))
    allowed = _directives(tokens)
    header = license_header.splitlines()
    if lines[:len(header)] == header:
        allowed.update(range(1, len(header) + 1))
    findings = []
    for token in tokens:
        line, col = token.start
        kind = "trailing" if token.line[:col].strip() else "comment"
        findings.append(Finding(line, col, "directive" if line in allowed else kind, token.string))
    for node, kind in _strings(source):
        col = len(lines[node.lineno - 1].encode()[:node.col_offset].decode())
        findings.append(Finding(node.lineno, col, kind, ast.get_source_segment(source, node)))
    return sorted(findings, key=lambda item: (item.line, item.col))
