import json
import re
import socket
import ssl
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from ultra_flow import commands, config, config_set, packs
from ultra_flow.scan import treesitter


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for key in ("HOME", "USERPROFILE", "APPDATA", "XDG_CONFIG_HOME"):
        monkeypatch.setenv(key, str(tmp_path))
    for key in ("UF_OFFLINE", "UV_OFFLINE"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))


def doctor(capsys, *args):
    commands.main(["doctor", "--json", *args])
    rows = json.loads(capsys.readouterr().out)["checks"]
    assert any(row["id"] == "sources" for row in rows), str(rows)
    return next(row for row in rows if row["id"] == "sources")


def route(capsys):
    assert commands.main(["install-route"]) == 0
    return capsys.readouterr().out


def test_mirror(tmp_path, capsys, monkeypatch):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            self.send_response(404 if self.path == "/simple/tree-sitter-java/" else 200)
            self.end_headers()

    state = tmp_path / ".ultra_flow"
    state.mkdir()
    packs.write_lock(state, {"Extra_Pack": packs.Pack("Extra_Pack", "local", "1", "abc", False)})
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        base = f"http://127.0.0.1:{server.server_port}"
        monkeypatch.setenv("UV_DEFAULT_INDEX", base + "/simple")
        config_set._write(config.user_file(), {"sources": {"kind": ["mirror"], "mirror": base + "/other"}})
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            row = doctor(capsys)
        finally:
            server.shutdown()
            thread.join()
    assert row["status"] == "fail"
    assert row["detail"] == f"{base}/simple/ missing tree-sitter-java"
    names = {"ultra-flow", "ziglang", "extra-pack", "tree-sitter", *(f"tree-sitter-{k}" for k in treesitter.EXTENSIONS)}
    assert sorted(requests) == sorted(f"/{index}/{name}/" for index in ("simple", "other") for name in names)


@pytest.mark.parametrize("variable", ["UF_OFFLINE", "UV_OFFLINE"])
def test_offline(variable, monkeypatch, capsys):
    monkeypatch.setenv(variable, "1")
    monkeypatch.setenv("UV_INDEX_URL", "https://mirror.invalid/simple")
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **kw: pytest.fail("DNS"))
    monkeypatch.setattr(socket.socket, "connect", lambda *a: pytest.fail("network"))
    monkeypatch.setattr("ultra_flow.lock.verify", lambda p: pytest.fail("online verification"))
    assert doctor(capsys, "--verify")["status"] == "skip"


@pytest.mark.parametrize("error,hint", [(ssl.SSLError(), "SSL_CERT_FILE"), (OSError("Tunnel connection failed"), "HTTPS_PROXY")])
def test_network_errors(error, hint, monkeypatch, capsys):
    def fail(url, timeout):
        assert timeout == 1.5
        raise urllib.error.URLError(error)

    monkeypatch.setenv("PIP_INDEX_URL", "https://mirror.invalid/simple")
    monkeypatch.setattr(urllib.request, "urlopen", fail)
    row = doctor(capsys)
    assert row["status"] == "fail" and hint in row["fix"]


def missing_grammar(name):
    raise ImportError(name)


def test_compiler(monkeypatch, capsys):
    monkeypatch.setenv("PATH", "")
    monkeypatch.setenv("UV_DEFAULT_INDEX", "https://corp/simple")
    monkeypatch.setattr(treesitter, "import_module", missing_grammar)
    config_set._write(config.user_file(), {"shell": "bash", "env": {"admin": "no"}})
    out = route(capsys)
    assert "--index-url https://corp/simple" in out
    for package in ("ultra-flow", "ziglang"):
        assert f"UV_DEFAULT_INDEX=https://corp/simple uv tool install {package}" in out
    assert 'CC="python -m ziglang cc"' in out and "needs admin" not in out


@pytest.mark.parametrize("system,command", [
    ("Windows", "Visual Studio Build Tools"), ("Darwin", "xcode-select --install"),
    ("Linux", "apt install build-essential"), ("Alpine", "apk add build-base"),
])
def test_admin_alternatives(system, command, capsys, monkeypatch):
    monkeypatch.setattr(treesitter, "import_module", missing_grammar)
    monkeypatch.setattr("platform.system", lambda: "Linux" if system == "Alpine" else system)
    monkeypatch.setattr("shutil.which", lambda exe: exe if exe == "apk" and system == "Alpine" else None)
    config_set._write(config.user_file(), {"env": {"admin": "yes"}, "sources": {"kind": ["offline"]}})
    out = route(capsys)
    assert "uv tool install ziglang --no-index --find-links ./wheels" in out
    assert f"needs admin): {command}" in out


def test_no_implicit_public_index(monkeypatch, capsys):
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **kw: pytest.fail("unselected source"))
    assert doctor(capsys)["status"] == "skip"
    config_set._write(config.user_file(), {"sources": {"kind": ["public"]}, "env": {"package_managers": ["brew"]}, "shell": "bash"})
    out = route(capsys)
    assert "brew install uv" in out and "brew install a-simeshin/ultra-flow/ultra-flow" in out
    assert "UV_DEFAULT_INDEX=https://pypi.org/simple uv tool install ultra-flow" in out


def test_routes(capsys):
    config_set._write(config.user_file(), {"sources": {"kind": ["offline"]}})
    out = route(capsys)
    assert "PATH" in out.upper() and "pip install" not in out
    assert "uv tool install ultra-flow --no-index --find-links ./wheels" in out
    config_set._write(config.user_file(), {"shell": "bash", "sources": {"kind": ["tap"], "tap": "corp/tools"}})
    assert "brew install corp/tools/ultra-flow" in route(capsys)
    config_set._write(config.user_file(), {"shell": "powershell", "sources": {
        "kind": ["index", "fork"], "index": "https://corp/simple", "fork": "https://corp/ultra_flow@v2"}})
    out = route(capsys)
    assert "$env:UV_DEFAULT_INDEX='https://corp/simple'" in out
    assert "uv tool install 'git+https://corp/ultra_flow@v2'" in out


def test_unprivileged_install():
    src = Path(__file__).resolve().parents[1] / "src"
    for path in src.rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts:
            text = path.read_text(encoding="utf-8", errors="ignore")
            assert "sudo" not in text, path
            assert not re.search(r"winreg\.(Set|Create|Delete|Save|Load|Connect)", text), path
    install = (src / "ultra_flow/sources.py").read_text(encoding="utf-8")
    assert not re.search(r"\b(open|write_text|write_bytes|mkdir|touch|os\.system|Popen|subprocess\.run)\(", install)


def test_private_index_credentials(monkeypatch, capsys):
    def fail(request, timeout):
        assert request.full_url == "https://corp/simple/ultra-flow/"
        assert request.unredirected_hdrs["Authorization"].startswith("Basic ")
        raise ssl.SSLError()

    monkeypatch.setenv("UV_INDEX_URL", "https://user:secret@corp/simple")
    monkeypatch.setattr(urllib.request, "urlopen", fail)
    out = route(capsys)
    assert "secret" not in out and "UV_INDEX_URL" in out
    row = doctor(capsys)
    assert "secret" not in str(row) and "UV_SYSTEM_CERTS=true" in row["fix"]
