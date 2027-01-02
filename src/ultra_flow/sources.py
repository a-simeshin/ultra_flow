"""Read-only installation advice and checks for the sources selected during setup."""

import base64
import platform
import shlex
import shutil
import ssl
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import unquote, urlsplit

from ultra_flow import __version__, config, lock, packs, update_sources
from ultra_flow.scan import treesitter

WHEELS = " --no-index --find-links ./wheels"


def offline(settings):
    kinds = settings.get("sources", {}).get("kind", [])
    return update_sources.offline() or kinds in (["offline"], "offline")


def indexes(settings):
    sources = settings.get("sources", {})
    kinds = sources.get("kind", [])
    urls = [sources[key] for key in ("index", "mirror") if sources.get(key) and (not kinds or key in kinds)]
    if url := lock.index(default=lock.PYPI if "public" in kinds else ""):
        urls.append(url)
    for url in urls:
        if not isinstance(url, str) or not url.startswith(("https://", "http://")) or not urlsplit(url).hostname:
            raise ValueError("Set an HTTP or HTTPS package index")
    return list(dict.fromkeys(url.rstrip("/") + "/" for url in urls))


def probe(index, names):
    missing = []
    parts = urlsplit(index)
    label = parts._replace(netloc=parts.netloc.rsplit("@", 1)[-1], query="", fragment="").geturl()

    for name in names:
        try:
            request = urllib.request.Request(label + name + "/")
            if parts.username is not None:
                auth = unquote(parts.username) + ":" + unquote(parts.password or "")
                token = base64.b64encode(auth.encode()).decode()
                request.add_unredirected_header("Authorization", "Basic " + token)
            with urllib.request.urlopen(request, timeout=1.5):
                pass
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                missing.append(name)
                continue
            return f"{label} HTTP {exc.code}", "Check HTTPS_PROXY" if exc.code == 407 else "Check index access"
        except (OSError, ValueError) as exc:
            if isinstance(getattr(exc, "reason", exc), ssl.SSLError):
                return f"{label} TLS failed", "Set UV_SYSTEM_CERTS=true or SSL_CERT_FILE"
            return f"{label} unreachable", "Check index access and HTTPS_PROXY"
    if missing:
        return f"{label} missing {', '.join(missing)}", "Mirror the missing packages"
    return "", ""


def quote(value, powershell):
    if powershell:
        return "'" + value.replace("'", "''") + "'"
    return shlex.quote(value)


def index_arg(index, powershell):
    if urlsplit(index).username is not None:
        # Keep credentials out of terminal output and shell history.
        key = lock.index_variable() if index == lock.index() else "UV_DEFAULT_INDEX"
        return f'"$env:{key}"' if powershell else f'"${key}"'
    return quote(index.rstrip("/"), powershell)


def install(package, index, powershell):
    if not index:
        return f"uv tool install {package}{WHEELS}"
    url = index_arg(index, powershell)
    prefix = f"$env:UV_DEFAULT_INDEX={url}\n" if powershell else f"UV_DEFAULT_INDEX={url} "
    return f"{prefix}uv tool install {package}"


def has_compiler():
    return any(shutil.which(exe) for exe in ("cc", "gcc", "clang", "cl"))


def compiler(settings, index, powershell):
    if has_compiler():
        return ""
    try:
        for lang in treesitter.EXTENSIONS:
            treesitter.import_module(f"tree_sitter_{lang}")
    except (ImportError, OSError):
        return compiler_advice(settings, index, powershell)
    return ""


def compiler_advice(settings, index, powershell):
    cc = '$env:CC="python -m ziglang cc"' if powershell else 'export CC="python -m ziglang cc"'
    # uv tools have isolated interpreters. Make the tool's Python available to CC.
    path = (r'$env:Path="$(uv tool dir)\ziglang\Scripts;$env:Path"' if powershell
            else 'export PATH="$(uv tool dir)/ziglang/bin:$PATH"')
    lines = [install("ziglang", index, powershell), path, cc]
    if settings.get("env", {}).get("admin") == "yes":
        system = platform.system()
        if system == "Windows":
            command = "Visual Studio Build Tools"
        elif system == "Darwin":
            command = "xcode-select --install"
        elif shutil.which("apk") or Path("/etc/alpine-release").exists():
            command = "apk add build-base"
        else:
            command = "apt install build-essential"
        lines.append(f"# Alternative (needs admin): {command}")
    return "\n".join(lines)


def shell(settings):
    return settings.get("shell", "powershell" if sys.platform == "win32" else "bash") == "powershell"


def check(state, settings):
    urls = [] if offline(settings) else indexes(settings)
    row = {"id": "sources", "status": "skip", "detail": "Offline or no index selected", "fix": ""}
    if urls:
        names = [lock.DIST, "tree-sitter", *(f"tree-sitter-{lang}" for lang in treesitter.EXTENSIONS),
                 *(lock.norm(name) for name in packs.read_lock(state)), "ziglang"]
        results = [probe(url, names) for url in urls]
        details = [detail for detail, _ in results if detail]
        row.update(status="fail" if details else "ok", detail="; ".join(details) or "All packages available",
                   fix="; ".join(dict.fromkeys(fix for _, fix in results if fix)))
    yield row
    if advice := compiler(settings, urls[0] if urls else "", shell(settings)):
        yield {"id": "compiler", "status": "warn", "detail": "Grammar wheel and C compiler unavailable", "fix": advice}


def route(settings):
    sources = settings.get("sources", {})
    kinds = sources.get("kind", [])
    powershell = shell(settings)
    local = offline(settings)
    urls = [] if local else indexes(settings)
    tap = sources.get("tap") if "tap" in kinds else None
    brew = "public" in kinds and "brew" in settings.get("env", {}).get("package_managers", [])
    if not local and tap:
        print("brew tap", quote(tap, powershell))
        print("brew install", quote(tap + "/uv", powershell))
        print("brew install", quote(tap + "/ultra-flow", powershell))
    elif not local and brew:
        # ponytail: no public uf tap exists yet, so Homebrew brings uv and the index below brings ultra-flow
        print("brew install uv")

    fork = ""
    if "fork" in kinds and not local:
        fork = sources.get("fork", "").removeprefix("git+")
        if not fork.startswith("https://") or urlsplit(fork).username is not None:
            raise ValueError("Set sources.fork to an HTTPS repository URL")
        if "@" not in urlsplit(fork).path:
            fork += "@v" + __version__
        fork = quote("git+" + fork, powershell)

    for url in urls:
        print("python -m pip install --user uv --index-url", index_arg(url, powershell))
        print(install(lock.DIST, url, powershell))
        if fork:
            print(install(fork, url, powershell))
    if local or "offline" in kinds or (fork and not urls):
        print("# From the extracted kit containing uv and wheels/")
        print('$env:Path="$PWD;$env:Path"' if powershell else 'export PATH="$PWD:$PATH"')
        if local or "offline" in kinds:
            print(install(lock.DIST, "", powershell))
        if fork and not urls:
            print(install(fork, "", powershell))
    elif not (urls or tap or brew):
        raise ValueError("Select an installation source with uf profile set sources.kind")
    if advice := compiler(settings, urls[0] if urls else "", powershell):
        print(advice)


def run(args):
    try:
        route(config._read(config.user_file()))
        return 0
    except (OSError, ValueError) as exc:
        print(f"uf: {exc}", file=sys.stderr)
        return 1
