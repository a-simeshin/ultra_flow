"""Read-only platform probes for uf doctor."""

import os
import platform
import shutil
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

FILESYSTEM = r"SYSTEM\CurrentControlSet\Control\FileSystem"


def _long_paths_enabled():
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, FILESYSTEM) as key:
            return winreg.QueryValueEx(key, "LongPathsEnabled")[0] == 1
    except (ImportError, OSError):
        return False


def _read(path):
    try:
        return Path(path).read_text(errors="replace")
    except OSError:
        return ""


def _run(args, root):
    try:
        result = subprocess.run(args, check=False, cwd=root, capture_output=True, encoding="utf-8",
                                errors="replace", timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def wsl_hook_command(event="<event>"):
    return ["wsl.exe", "uf", "hook", event]


def _compare_sides(root, windows, run, details, fixes):
    for tool, args, label in (
        ("uf", ["--version"], "uf --version"),
        ("git", ["config", "--get", "core.autocrlf"], "core.autocrlf"),
        ("git", ["config", "--get", "core.filemode"], "core.filemode"),
    ):
        win = run([tool + ".exe", *args], root)
        linux = run([*(["wsl.exe"] if windows else []), tool, *args], root)
        if win is not None and linux is not None and win != linux:
            details.append(f"{label} mismatch (Windows {win}, WSL {linux})")
            fixes.append(f"Align {label} on Windows and WSL")


def _grammars(details, fixes, nix):
    from ultra_flow.scan import treesitter

    try:
        import tree_sitter

        installed = version("tree-sitter")
        if nix and installed.split(".")[:2] == ["0", "25"]:
            fixes.append("Nix tree-sitter 0.25 may be incompatible with the grammar ABI. Use tree-sitter >=0.27.0")
        details.append(f"tree-sitter {installed} (ABI {tree_sitter.LANGUAGE_VERSION})")
    except (ImportError, OSError, AttributeError) as exc:
        fixes.append(f"Install tree-sitter >=0.27.0 ({exc})")
        return
    for lang, suffixes in treesitter.EXTENSIONS.items():
        package = f"tree-sitter-{lang}"
        try:
            # Exercise the scanner's actual capsule and parser, including both TypeScript dialects.
            for suffix in suffixes if lang == "typescript" else suffixes[:1]:
                list(treesitter.nodes(b"", suffix))
            details.append(f"{package} {version(package)}")
        except (ImportError, OSError, AttributeError, TypeError, ValueError, RuntimeError) as exc:
            details.append(f"{package} unavailable or incompatible with the grammar ABI ({exc})")
            fixes.append(f"Reinstall {package} with tree-sitter >=0.27.0")


def check_platform(root, *, env=None, read=_read, exists=os.path.exists, run=_run,
                   registry=_long_paths_enabled, which=shutil.which):
    env = os.environ if env is None else env
    windows = sys.platform == "win32"
    linux = sys.platform == "linux"
    arch = platform.machine().lower()
    arm = arch in ("arm64", "aarch64")
    musl = linux and ("musl" in platform.libc_ver()[0].lower() or exists("/etc/alpine-release"))
    nix = linux and ("NIX_STORE" in env or exists("/etc/NIXOS") or exists("/nix/store"))
    wsl = linux and ("WSL_DISTRO_NAME" in env or "microsoft" in read("/proc/version").lower())
    path = str(root).replace("\\", "/").lower()
    unc = windows and path.startswith(("//wsl$/", "//wsl.localhost/"))
    details = [f"{sys.platform} {arch}"]
    fixes = []
    if musl:
        details.append("musl")
    if nix:
        details.append("Nix")
    if arm and (musl or windows):
        details.append("With limits: providers build or replace missing grammars")
        # Wheel coverage of the versions in uv.lock.
        gaps = "tree-sitter-cpp, tree-sitter-java, tree-sitter-typescript" if musl else "none"
        details.append(f"Grammars without a wheel: {gaps}")
        details.append("Build missing grammars with python -m ziglang cc (E9-28)")
    elif arch not in ("amd64", "x86_64", "arm64", "aarch64") or sys.platform not in ("linux", "darwin", "win32"):
        details.append("Unlisted platform: no support guarantee")
    elif musl or nix:
        details.append("Checked at install: uf doctor verifies the install")
    else:
        details.append("Full: everything works, checked in CI on every release")

    if musl or nix:
        _grammars(details, fixes, nix)
    if nix and not (which("nix-ld") or exists("/run/current-system/sw/bin/nix-ld")):
        fixes.append("Enable nix-ld for uv's Python")
    if windows:
        details.append("no runtime sandbox on native Windows, the gates are the only guard")
        if run(["git", "config", "--bool", "--get", "core.longpaths"], root) != "true":
            fixes.append("git config --global core.longpaths true")
        if not registry():
            fixes.append(fr"needs admin: ask IT to run reg add HKLM\{FILESYSTEM} /v LongPathsEnabled /t REG_DWORD /d 1 /f")
        if fixes:
            fixes.append("Alternatively set worktrees.dir to a short worktree directory")
    if wsl or unc:
        details.append("WSL")
        if unc:
            fixes.append("Run hooks via " + " ".join(wsl_hook_command()))
        if path == "/mnt/c" or path.startswith("/mnt/c/"):
            fixes.append("Move the clone from /mnt/c into WSL with git clone <repository-url> ~/project")
        _compare_sides(root, windows, run, details, fixes)
    return "warn" if fixes else "ok", ", ".join(details), ". ".join(fixes)
