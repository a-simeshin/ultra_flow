import shutil
import sys
from pathlib import Path

import pytest

FIXTURE = Path(__file__).resolve().parent / "fixtures/projects/minimal"


@pytest.fixture(autouse=True)
def _private_cache(tmp_path_factory, monkeypatch):
    """Hooks keep per-session memory in the user cache; tests never touch the real one."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path_factory.mktemp("cache")))
    # Doctor must never probe the developer's or CI runner's package index.
    for env in ("UV_DEFAULT_INDEX", "UV_INDEX_URL", "PIP_INDEX_URL"):
        monkeypatch.delenv(env, raising=False)
    for env in ("CLAUDE_CONFIG_DIR", "GIGACODE_HOME"):  # uf doctor reads installed runtime hooks; never the real ones
        monkeypatch.setenv(env, str(tmp_path_factory.mktemp(env.lower())))

# Project settings whose Level A check (A1) passes.
READY = '[[paths]]\nglob = "**"\nprofile = "software"\ncheck.fast = ["python", "-c", "pass"]\ncheck.full = ["python", "-c", "pass"]\n'


@pytest.fixture
def tmp(tmp_path):
    shutil.copytree(FIXTURE, tmp_path / "proj")
    (tmp_path / "home").mkdir()
    return tmp_path


def fake_tool(path: Path, code: str) -> Path:
    """A fake CLI at `path` running Python `code` (argv in sys.argv); a .cmd shim makes it callable on Windows."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!{sys.executable}\nimport os, sys\n{code}\n", encoding="utf-8")
    path.chmod(0o755)
    path.with_name(path.name + ".cmd").write_text(f'@"{sys.executable}" "%~dp0{path.name}" %*\r\n', encoding="utf-8")
    return path
