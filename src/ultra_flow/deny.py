"""Profile `deny_commands`: shell commands that change a real environment; the agent prepares them, the human runs them.

Best effort: writes through the shell are outside the guarantees. A pattern is a command line tokenised with shlex; its
first token is the program, the rest must follow in order (other tokens may sit between them), and `*` matches any one
token. `--key=value` counts as `--key value`. Compound commands are checked per part (`&&`, `||`, `;`, `|`).
"""

import shlex
from pathlib import PurePath

SEPARATORS = {"&&", "||", ";", "|", "&", ";;", "|&"}


def _tokens(text: str) -> list[str]:
    out = []
    for token in text:
        key, eq, value = token.partition("=")
        out += [key, value] if eq and key.startswith("--") else [token]
    return out


def parts(command: str) -> list[list[str]]:
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        tokens = command.split()
    out, current = [], []
    for token in tokens:
        if token in SEPARATORS:
            out.append(current)
            current = []
        else:
            current.append(token)
    return [_tokens(p) for p in [*out, current] if p]


def _follows(pattern: list[str], argv: list[str]) -> bool:
    if not argv or PurePath(argv[0]).name != pattern[0]:
        return False
    i = 1
    for want in pattern[1:]:
        while i < len(argv) and want not in ("*", argv[i]):
            i += 1
        if i == len(argv):
            return False
        i += 1
    return True


def match(command: str, patterns: list[str]) -> str | None:
    """The deny reason for the first part of `command` that matches a pattern, else None."""
    for argv in parts(command):
        for pattern in patterns:
            tokens = _tokens(shlex.split(pattern))
            if tokens and _follows(tokens, argv):
                return (f"uf: `{' '.join(argv)}` changes a real environment (profile deny_commands: {pattern}). "
                        f"Prepare the command; the human runs it.")
    return None
