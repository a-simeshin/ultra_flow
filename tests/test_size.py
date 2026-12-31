import shutil
import subprocess
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures/openspec/size"


@pytest.mark.parametrize(("fixture", "expected"), [
    ("research", "Research: no files"),
    ("xs", "XS: 2 files; modules: ."),
    ("s", "S: 3 files; modules: ."),
    ("m", "M: 4 files; modules: ."),
    ("l", "L: 1 files; modules: .; migration: db/migration/V1.sql"),
    ("contract", "M: 1 files; modules: .; contract: src/application-prod.yaml"),
    ("modules", "M: 2 files; modules: app, app/lib"),
    ("multi-contract", "L: 2 files; modules: app, app/lib; contract: app/lib/api.proto"),
])
def test_size(tmp_path, fixture, expected):
    (tmp_path / ".ultra_flow").mkdir()
    (tmp_path / "app/lib").mkdir(parents=True)
    (tmp_path / "app/pom.xml").touch()
    (tmp_path / "app/lib/package.json").touch()
    shutil.copytree(FIXTURES / fixture, tmp_path / "openspec/changes/demo")
    result = subprocess.run(["uf", "-C", str(tmp_path), "size", "demo"], capture_output=True, text=True, check=True)
    assert result.stdout == expected + "\n"
