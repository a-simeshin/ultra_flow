import shutil
import subprocess
from importlib.resources import files
from pathlib import Path

from ultra_flow import runtimes

PACKAGED = Path(str(files("ultra_flow") / "runtimes"))


def _validate(folder: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["uf", "runtimes", "validate", "--dir", str(folder)], capture_output=True, text=True, check=False)


def test_packaged_descriptors_validate():
    r = _validate(PACKAGED)
    assert r.returncode == 0, r.stdout
    assert all(not p for p in runtimes.validate_dir().values())


def _copy(tmp_path: Path, old: str, new: str) -> Path:
    shutil.copytree(PACKAGED, tmp_path / "rt")
    f = tmp_path / "rt/claude-code.toml"
    text = f.read_text(encoding="utf-8")
    assert old in text
    f.write_text(text.replace(old, new, 1), encoding="utf-8")
    return tmp_path / "rt"


def test_missing_key_exits_1(tmp_path):
    r = _validate(_copy(tmp_path, 'usage = { status = "verified", value = "transcript", evidence = "bench/results/live-claude-code.json#S1" }\n', ""))
    assert r.returncode == 1 and "facts.usage: missing" in r.stdout


def test_verified_needs_evidence(tmp_path):
    r = _validate(_copy(tmp_path, ', evidence = "bench/results/live-claude-code.json#route" }', " }"))
    assert r.returncode == 1 and "facts.skill_hookable: verified needs evidence" in r.stdout


def test_full_needs_all_three_requirements(tmp_path):
    r = _validate(_copy(tmp_path, 'prompt_text = { status = "verified", evidence = "bench/results/live-claude-code.json#S7" }',
                        'prompt_text = { status = "unverified" }'))
    assert r.returncode == 1 and "full needs block, artifact and prompt_text verified" in r.stdout
