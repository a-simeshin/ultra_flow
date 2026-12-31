import shutil
from pathlib import Path

import pytest

FIXTURE = Path(__file__).resolve().parent / "fixtures/projects/minimal"


@pytest.fixture
def tmp(tmp_path):
    shutil.copytree(FIXTURE, tmp_path / "proj")
    (tmp_path / "home").mkdir()
    return tmp_path
