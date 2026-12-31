import re
from importlib import import_module

from ultra_flow.scan.python import Finding

EXTENSIONS = {
    "go": (".go",),
    "java": (".java",),
    "cpp": (".c", ".cc", ".cpp", ".cxx", ".h", ".hpp"),
    "rust": (".rs",),
    "javascript": (".js", ".mjs", ".cjs", ".jsx"),
    "typescript": (".ts", ".tsx"),
}
LANGUAGES = {ext: lang for lang, extensions in EXTENSIONS.items() for ext in extensions}

GO = re.compile(
    r"//go:(?:build|generate|embed)(?=\s|$)|//nolint(?=[:\s]|$)|// Code generated .*DO NOT EDIT\.\s*$"
)
JS = re.compile(
    r"//\s*(?:eslint-disable(?:-line|-next-line)?|@ts-expect-error|@ts-ignore|prettier-ignore)(?=[:\s]|$)"
    r"|///\s*<reference(?=[\s/>]|$)|/\*\s*webpackChunkName(?=[:\s]|\*/)"
)
DIRECTIVES = {"go": GO, "rust": re.compile(r"// SAFETY:"), "javascript": JS, "typescript": JS}


COMMENT_TYPES = {"comment", "line_comment", "block_comment"}


def parse(source, suffix):
    from tree_sitter import Language, Parser

    lang = LANGUAGES[suffix]
    grammar = import_module(f"tree_sitter_{lang}")
    if lang == "typescript":
        capsule = grammar.language_tsx() if suffix == ".tsx" else grammar.language_typescript()
    else:
        capsule = grammar.language()
    return Parser(Language(capsule)).parse(source).root_node


def nodes(source, suffix, stop_at=COMMENT_TYPES, *, leaves=False):
    stack = [parse(source, suffix)]
    while stack:
        node = stack.pop()
        if node.type in stop_at or (leaves and not node.child_count):
            yield node
        else:
            stack.extend(reversed(node.children))


def comments(source: str, suffix: str, *, license_header="") -> list[Finding]:
    source = source.replace("\r\n", "\n").replace("\r", "\n")
    lines = source.split("\n")
    header = license_header.splitlines()
    header_size = len(header) if lines[:len(header)] == header else 0
    directive = DIRECTIVES.get(LANGUAGES[suffix])
    findings = []
    for node in nodes(source.encode(), suffix):
        row, byte_col = node.start_point
        prefix = lines[row].encode()[:byte_col].decode()
        text = node.text.decode().removesuffix("\n")
        if row + text.count("\n") < header_size or (directive and directive.match(text)):
            kind = "directive"
        elif text.startswith(("/**", "///", "//!")):
            kind = "doc"
        elif "\n" in text:
            kind = "multiline"
        elif text.startswith("/*") and lines[row][len(prefix) + len(text):].strip():
            kind = "inline"
        elif prefix.strip():
            kind = "trailing"
        else:
            kind = "comment"
        findings.append(Finding(row + 1, len(prefix), kind, text))
    return findings
