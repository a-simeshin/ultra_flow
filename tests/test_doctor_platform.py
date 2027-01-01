import ast
import json
from pathlib import Path

import pytest

from ultra_flow import config
from ultra_flow import doctor_platform as doctor
from ultra_flow.principles.doctor import readiness
from ultra_flow.scan import treesitter


def test_platform_is_always_reported(tmp_path, capsys):
    readiness(tmp_path, True)
    checks = json.loads(capsys.readouterr().out)["checks"]
    assert "platform" in {row["id"] for row in checks}


@pytest.fixture
def probe(monkeypatch):
    def check(system="linux", machine="x86_64", libc="glibc", root="/project", files=(),
              env=None, answers=None, registry=False, proc=""):
        monkeypatch.setattr(doctor.sys, "platform", system)
        monkeypatch.setattr(doctor.platform, "machine", lambda: machine)
        monkeypatch.setattr(doctor.platform, "libc_ver", lambda: (libc, ""))
        status, detail, fix = doctor.check_platform(
            root, env=env or {}, exists=files.__contains__, read=lambda p: proc if p == "/proc/version" else "",
            run=lambda args, cwd: (answers or {}).get(" ".join(args)), registry=lambda: registry,
            which=lambda name: None,
        )
        return status, detail + " " + fix
    return check


@pytest.mark.parametrize("system", ["darwin", "linux", "win32"])
def test_full(probe, system):
    status, message = probe(system, registry=True, answers={"git config --bool --get core.longpaths": "true"})
    assert status == "ok" and "Full" in message and "every release" in message


def test_alpine(probe):
    status, message = probe(files={"/etc/alpine-release"})
    assert status == "ok" and "musl" in message and "Checked at install" in message
    for package in ["tree-sitter", *(f"tree-sitter-{lang}" for lang in treesitter.EXTENSIONS)]:
        assert f"{package} {doctor.version(package)}" in message


def test_musl_arm(probe):
    _, message = probe(libc="musl", machine="aarch64")
    assert "With limits" in message and "python -m ziglang cc" in message
    assert "without a wheel: tree-sitter-cpp, tree-sitter-java, tree-sitter-typescript" in message


@pytest.mark.parametrize("files,env", [({"/etc/NIXOS"}, {}), ({"/nix/store"}, {}), (set(), {"NIX_STORE": "/store"})])
def test_nix(probe, monkeypatch, files, env):
    monkeypatch.setattr(doctor, "version", lambda package: "0.25.1")
    status, message = probe(files=files, env=env)
    assert status == "warn" and "Nix tree-sitter 0.25" in message and "grammar ABI" in message
    assert "nix-ld for uv's Python" in message


def test_broken_grammar(probe, monkeypatch):
    original = treesitter.import_module

    def load(name):
        if name == "tree_sitter_java":
            raise ImportError("missing grammar")
        return original(name)

    monkeypatch.setattr(treesitter, "import_module", load)
    status, message = probe(files={"/etc/NIXOS", "/run/current-system/sw/bin/nix-ld"})
    assert status == "warn" and "tree-sitter-java unavailable" in message
    assert "nix-ld" not in message and "tree-sitter-typescript" in message


def test_longpaths_off(probe, tmp_path):
    (tmp_path / "config.toml").write_text('[worktrees]\ndir = "C:/wt"\n')
    assert config.load(tmp_path, project_only=True)["worktrees.dir"][0] == "C:/wt"
    status, message = probe("win32", machine="ARM64", answers={"git config --bool --get core.longpaths": "false"})
    assert status == "warn" and "With limits" in message
    assert "git config --global core.longpaths true" in message
    assert "needs admin: ask IT" in message and r"reg add HKLM\SYSTEM" in message
    assert "LongPathsEnabled /t REG_DWORD /d 1" in message
    assert "short worktree directory" in message and "worktrees.dir" in message
    assert "no runtime sandbox on native Windows, the gates are the only guard" in message


def test_mounted_clone(probe):
    status, message = probe(env={"WSL_DISTRO_NAME": "Ubuntu"}, root="/mnt/c/project")
    assert status == "warn" and "Move the clone from /mnt/c" in message and "git clone" in message


@pytest.mark.parametrize("server", ["wsl$", "wsl.localhost"])
def test_unc(probe, server):
    status, message = probe("win32", root=fr"\\{server}\Ubuntu\home\project",
                            answers={"wsl.exe uf --version": "uf 1", "uf.exe --version": "uf 2"})
    assert status == "warn" and "wsl.exe uf hook <event>" in message
    assert "uf --version mismatch" in message
    assert doctor.wsl_hook_command("Stop") == ["wsl.exe", "uf", "hook", "Stop"]


@pytest.mark.parametrize("command,label", [
    ("uf --version", "uf --version"),
    ("git config --get core.autocrlf", "core.autocrlf"),
    ("git config --get core.filemode", "core.filemode"),
])
def test_wsl_mismatch(probe, command, label):
    win = command.replace(" ", ".exe ", 1)
    status, message = probe(proc="Linux Microsoft-standard-WSL2", answers={command: "1", win: "2"})
    assert status == "warn" and f"{label} mismatch (Windows 2, WSL 1)" in message


def test_read_only_probes():
    tree = ast.parse(Path(doctor.__file__).read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and ast.unparse(node.value) == "winreg":
            assert node.attr in {"OpenKey", "HKEY_LOCAL_MACHINE", "QueryValueEx"}
        if isinstance(node, (ast.List, ast.Tuple)):
            values = [item.value for item in node.elts if isinstance(item, ast.Constant)]
            if "config" in values:
                assert "--get" in values
            assert "reg" not in values
