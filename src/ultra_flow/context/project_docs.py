"""Repository documents explicitly registered as project knowledge."""

from pathlib import Path

from ultra_flow import config


def registered(state: Path) -> dict[Path, Path]:
    patterns = config._read(state / "config.toml").get("knowledge", {}).get("project_docs", [])
    if not isinstance(patterns, list):
        raise config.ConfigError("knowledge.project_docs must be a list of repository paths")
    root = state.parent
    resolved = root.resolve()
    docs = {}
    for pattern in patterns:
        if not isinstance(pattern, str) or not pattern.strip() or Path(pattern).anchor or ".." in Path(pattern).parts:
            raise config.ConfigError("knowledge.project_docs requires repository-relative patterns")
        # On Python 3.12 a trailing ** alone matches directories only.
        if pattern == "**" or pattern.endswith("/**"):
            pattern += "/*"
        for path in root.glob(pattern):
            relative = path.relative_to(root)
            if any(part.startswith(".") for part in relative.parts):
                continue
            if path.is_file() and path.resolve() == resolved / relative:
                docs[path] = relative
    return docs


def kind(path: Path) -> str | None:
    if "adr" in path.parent.parts:
        return "adr"
    name = path.stem.lower()
    return name if name in {"glossary", "product", "design"} else None
