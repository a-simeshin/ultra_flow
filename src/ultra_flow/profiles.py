"""Discipline profiles: profile.toml from a package or the project, merged along `extends`, with per-path selection.

A profile says what counts as the product, how to verify it and which module modes to use. It is found in
`.ultra_flow/profiles/<name>/` first, then in installed packs (`profiles/<name>/`), then in uf's own
`profiles/<name>/`; the closer one wins. Keys outside FIELDS are config keys and join the `profile` layer of
`uf config list` as `profile:<name>`.
"""

import tomllib
from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath

from ultra_flow import config, modules, packs

FIELDS = {"name", "indicators", "product", "exclude", "checks", "triggers", "deny_commands", "scope", "extends"}


class ProfileError(ValueError):
    pass


def _strings(value) -> bool:
    return isinstance(value, list) and all(isinstance(v, str) and v for v in value)


def validate(data: dict, path: Path) -> None:
    def fail(why: str):
        raise ProfileError(f"{path}: {why}")

    if "name" in data and (not isinstance(data["name"], str) or data["name"] != path.parent.name):
        fail(f"name: expected {path.parent.name!r}, the directory name")
    if "extends" in data and not (isinstance(data["extends"], str) and data["extends"]):
        fail("extends: a profile name")
    indicators = data.get("indicators", {})
    if not isinstance(indicators, dict) or set(indicators) - {"globs", "dependencies"} or not all(
            _strings(v) for v in indicators.values()):
        fail("indicators: a table with globs and dependencies lists")
    product = data.get("product", [])
    if not (isinstance(product, str) and product or _strings(product)):
        fail("product: a product kind (software, docs, architecture) or a list of globs")
    for key in ("exclude", "triggers", "deny_commands"):
        if key in data and not _strings(data[key]):
            fail(f"{key}: a list of strings")
    checks = data.get("checks", {})
    if not isinstance(checks, dict) or set(checks) - {"fast", "full"} or not all(
            isinstance(c, str) and c.strip() or _strings(c) and c for c in checks.values()):
        fail("checks: a table with fast and full commands (a string or an argv list)")
    scope = data.get("scope", {})
    if not isinstance(scope, dict) or not all(_strings(v) for v in scope.values()):
        fail("scope: principle id to a list of globs")
    modes = data.get("modules", {})
    if not isinstance(modes, dict):
        fail("modules: module id to a mode or a table")


def roots(state: Path | None) -> list[Path]:
    """Search order: project, installed packs, uf's own profiles."""
    installed = sorted(packs.installed(state).values(), key=lambda p: p.name) if state else []
    return ([state / "profiles"] if state else []) + [p.root / "profiles" for p in installed] + [
        Path(str(modules.builtin_dir().parent / "profiles"))]


def find(state: Path | None, name: str) -> Path | None:
    if not name or "/" in name or "\\" in name or name.startswith("."):
        return None
    return next((r / name / "profile.toml" for r in roots(state) if (r / name / "profile.toml").is_file()), None)


def names(state: Path | None) -> dict[str, Path]:
    found: dict[str, Path] = {}
    for root in roots(state):
        for path in sorted(root.glob("*/profile.toml")):
            found.setdefault(path.parent.name, path)
    return found


def _merge(base: dict, layer: dict) -> dict:
    """Tables merge by key, so a profile overriding one check keeps the rest; other values replace."""
    out = dict(base)
    for key, value in layer.items():
        out[key] = _merge(out[key], value) if isinstance(value, dict) and isinstance(out.get(key), dict) else value
    return out


def _sources(data: dict, source: str, prefix: str = "") -> dict[str, str]:
    flat = {}
    for key, value in data.items():
        if isinstance(value, dict) and value:
            flat |= _sources(value, source, f"{prefix}{key}.")
        else:
            flat[f"{prefix}{key}"] = source
    return flat


def resolve(state: Path | None, name: str, seen: tuple[str, ...] = ()) -> tuple[dict, dict[str, str]]:
    """The merged profile and, per dotted key, the profile that set it."""
    if name in seen:
        raise ProfileError(f"profile {name!r}: extends cycle {' -> '.join((*seen, name))}")
    path = find(state, name)
    if path is None:
        raise ProfileError(f"profile {name!r} not found")
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ProfileError(f"{path}: {exc}") from exc
    validate(data, path)
    base, sources = resolve(state, data["extends"], (*seen, name)) if "extends" in data else ({}, {})
    own = {k: v for k, v in data.items() if k != "extends"}
    return _merge(base, own), sources | _sources(own, f"profile:{name}")


def settings(state: Path | None, name: str) -> tuple[dict, dict[str, str]]:
    """The config part of a profile (everything outside FIELDS), ready for config._flatten."""
    data, sources = resolve(state, name)
    return {k: v for k, v in data.items() if k not in FIELDS}, sources


def for_file(state: Path | None, file: str) -> list[str]:
    """Profiles for a repository-relative file: the most specific [[paths]] entry, else config.profile."""
    path = PurePosixPath(file.replace("\\", "/"))
    best, length = None, -1
    for entry in config._read(state / "config.toml").get("paths", []) if state else []:
        if not isinstance(entry, dict) or not (entry.get("profiles") or entry.get("profile")):
            continue
        if isinstance(entry.get("path"), str) and (path == PurePosixPath(entry["path"]) or
                                                   PurePosixPath(entry["path"]) in path.parents):
            size = len(PurePosixPath(entry["path"]).parts)
        elif isinstance(entry.get("glob"), str) and fnmatchcase(str(path), entry["glob"]):
            size = 0
        else:
            continue
        if size > length:
            best, length = entry, size
    if best is not None:
        chosen = best.get("profiles") or [best["profile"]]
        if not _strings(chosen):
            raise ProfileError("[[paths]] profiles: a list of profile names")
        return list(chosen)
    name = config.load(state).get("profile", (None,))[0]
    return [name] if name else []


def deny_commands(state: Path) -> list[str]:
    """`deny_commands` of every profile the project enables (config.profile and [[paths]] entries), in order."""
    chosen = [config.load(state).get("profile", (None,))[0]]
    for entry in config._read(state / "config.toml").get("paths", []):
        if isinstance(entry, dict):
            chosen += entry.get("profiles") or [entry.get("profile")]
    out = []
    for name in dict.fromkeys(n for n in chosen if isinstance(n, str) and n):
        try:
            out += [c for c in resolve(state, name)[0].get("deny_commands", []) if c not in out]
        except ProfileError:
            continue  # uf doctor reports a broken profile; the guard stays best effort
    return out
