"""Match stack-defined test tokens on selected one-based source lines."""

import re
import tokenize
import tomllib
from dataclasses import dataclass
from pathlib import Path

from ultra_flow import packs
from ultra_flow.scan import PYTHON, treesitter
from ultra_flow.scan.python import source_tokens


@dataclass(frozen=True)
class Hit:
    id: str
    group: str
    line: int
    text: str


def load_rules(state: Path) -> list[dict]:
    """Read verified packs, then project stacks in name order. IDs are local to a group."""
    files = [pack.root / "stack.toml" for pack in packs.installed(state).values()]
    files.extend(sorted((state / "stacks").glob("*/stack.toml")))
    groups = {}
    for path in files:
        if not path.is_file():
            continue
        with path.open("rb") as stream:
            tokens = tomllib.load(stream).get("tokens", {})
        for group, section in tokens.items():
            rules = groups.setdefault(group, {})
            if section.get("override", False):
                rules.clear()
            for rule in section["rules"]:
                rules[rule["id"]] = dict(rule, group=group)
    return [rule for rules in groups.values() for rule in rules.values()]


def _python(text):
    for token in source_tokens(text):
        line = token.start[0]
        if token.type in (tokenize.COMMENT, tokenize.NL):
            continue
        if token.type == tokenize.STRING:
            value = token.string.lstrip("rRbBuU")
            width = 3 if value.startswith(('"""', "'''")) else 1
            yield line, None, value[width:-width]
        elif token.type == tokenize.FSTRING_MIDDLE:
            yield line, None, token.string
        else:
            yield line, token.string, None


_STRINGS = {"string", "string_literal", "raw_string_literal", "interpreted_string_literal"}
_STOP = treesitter.COMMENT_TYPES | _STRINGS | {"regex", "character_literal", "char_literal"}


def _tree(text, suffix):
    for node in treesitter.nodes(text.encode(), suffix, _STOP, leaves=True):
        if node.type in treesitter.COMMENT_TYPES:
            continue
        line = node.start_point[0] + 1
        if node.type in _STRINGS:
            content = b"".join(c.text for c in node.named_children if c.type != "raw_string_delimiter")
            yield line, None, content.decode()
        elif node.type == "string_fragment":  # Template substitutions remain code.
            yield line, None, node.text.decode()
        elif node.type.endswith("identifier") or node.type in (".", "("):
            yield line, node.text.decode(), None
        else:
            yield line, "", None


def _code_pattern(pattern):
    """Match literal identifiers, with an optional final prefix wildcard or call opener."""
    parts = re.split(r"([.(])", pattern)
    return [re.compile(re.escape(p.removesuffix("*")) + (r"\w*" if p.endswith("*") else ""))
            for p in parts if p]


def find(path, text, lines, rules) -> list[Hit]:
    """Tokenize the whole file so multiline comments and strings retain their context."""
    suffix = Path(path).suffix
    selected = set(lines)
    if not selected:
        return []
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if suffix in PYTHON:
        tokens = list(_python(text))
    elif suffix in treesitter.LANGUAGES:
        tokens = list(_tree(text, suffix))
    else:
        return []
    code, strings = [], []
    for rule in rules:
        if rule["in"] == "code":
            code.append((rule, _code_pattern(rule["pattern"])))
        elif rule["in"] == "string":
            strings.append((rule, re.compile(rule["pattern"])))
        else:
            raise ValueError(f"Unknown token target: {rule['in']}")
    hits = []
    for i, (line, word, literal) in enumerate(tokens):
        if literal is not None:
            for rule, regex in strings:
                for match in regex.finditer(literal):
                    row = line + literal.count("\n", 0, match.start())
                    if row in selected:
                        hits.append(Hit(rule["id"], rule["group"], row, match.group()))
        elif word and line in selected:
            for rule, parts in code:
                span = tokens[i:i + len(parts)]
                if len(span) == len(parts) and all(p.fullmatch(t[1] or "") for p, t in zip(parts, span)):
                    hits.append(Hit(rule["id"], rule["group"], line, "".join(t[1] for t in span)))
    return hits
