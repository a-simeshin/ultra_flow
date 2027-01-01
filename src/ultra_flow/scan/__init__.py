"""Comment scanning of source files, dispatched by extension; unknown languages return None."""

from functools import lru_cache
from pathlib import Path

from ultra_flow import project
from ultra_flow.principles import config as principles
from ultra_flow.scan import treesitter
from ultra_flow.scan.python import Finding, comments

PYTHON = (".py", ".pyi", ".pyw")


def _license_header(path, text, state, settings):
    python = path.suffix in PYTHON
    if not text.startswith("#" if python else ("//", "/*")):
        return ""
    if "license_header" in settings:
        return settings["license_header"]
    root = state.root if state else next(
        (p for p in path.resolve().parents if (p / ".git").exists()), path.parent
    )
    if text.startswith("/*"):
        block, end, _ = text.partition("*/")
        header = (block + end).splitlines()
    else:
        header = []
        for line in text.splitlines():
            if not line.startswith("#" if python else "//"):
                break
            header.append(line)
    if not any(word in "\n".join(header).lower() for word in MARKERS):
        return ""
    extensions = PYTHON if python else treesitter.EXTENSIONS[treesitter.LANGUAGES[path.suffix]]
    return _common_header(root, tuple(header), extensions)


MARKERS = ("copyright", "license", "©")


# ponytail: cached for the life of the process (one gate run); a long-lived caller clears it after files change
@lru_cache(maxsize=64)
def _common_header(root: Path, header: tuple[str, ...], extensions: tuple[str, ...]) -> str:
    """The leading lines of `header` shared by most files of this language under root; one walk per root and header."""
    total = 0
    matches = [0] * len(header)
    for folder, dirs, files in root.walk():
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for name in files:
            file = folder / name
            if file.suffix not in extensions or file.is_symlink() or not file.is_file():
                continue
            total += 1
            with file.open(encoding="utf-8", errors="replace") as stream:
                for i, line in enumerate(header):
                    if stream.readline().rstrip("\n") != line:
                        break
                    matches[i] += 1
    length = sum(n >= 2 and n * 2 > total for n in matches)
    common = "\n".join(header[:length])
    return common if any(word in common.lower() for word in MARKERS) else ""


def marker(text, markers):
    body = text.lstrip("#/*! ").strip()
    if isinstance(markers, list):
        return next((m for m in markers if isinstance(m, str) and m.strip() and body.startswith(m)), None)
    return None


def scan_file(path, text: str, *, include_markers=False) -> list[Finding] | None:
    path = Path(path)
    if path.suffix not in PYTHON and path.suffix not in treesitter.LANGUAGES:
        return None
    state = project.find(path.parent)
    settings = principles.read(state.state).get("b11", {}) if state else {}
    header = _license_header(path, text, state, settings)
    if path.suffix in PYTHON:
        items = comments(text, license_header=header)
    else:
        items = treesitter.comments(text, path.suffix, license_header=header)
    markers = settings.get("allow_markers", [])
    if include_markers or not markers:
        return items
    return [item for item in items if item.kind in {"directive", "docstring", "string_statement"}
            or not marker(item.text, markers)]


def code_lines(path, text: str) -> set[int]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    suffix = Path(path).suffix
    if suffix in treesitter.LANGUAGES:
        findings = treesitter.comments(text, suffix)
    else:
        findings = comments(text) if suffix in PYTHON else []
    for item in reversed(findings):
        for offset, part in enumerate(item.text.split("\n")):
            index = item.line - 1 + offset
            col = 0 if offset else item.col
            line = lines[index]
            rest = line[col + len(part):]
            if suffix in PYTHON:
                rest = rest.lstrip().removeprefix(";")
            lines[index] = line[:col] + rest
    return {i for i, line in enumerate(lines, 1) if line.strip()}
