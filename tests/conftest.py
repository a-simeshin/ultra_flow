import shutil
from pathlib import Path

import pytest

FIXTURE = Path(__file__).resolve().parent / "fixtures/projects/minimal"


@pytest.fixture(autouse=True)
def _private_cache(tmp_path_factory, monkeypatch):
    """Hooks keep per-session memory in the user cache; tests never touch the real one."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path_factory.mktemp("cache")))


@pytest.fixture
def tmp(tmp_path):
    shutil.copytree(FIXTURE, tmp_path / "proj")
    (tmp_path / "home").mkdir()
    return tmp_path
