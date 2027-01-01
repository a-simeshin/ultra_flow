import json
import os
from pathlib import Path

import pytest
from conftest import fake_tool
from test_lock import SHA, doctor, env  # noqa: F401

from ultra_flow import cli, lock

# Recorded from https://pypi.org/integrity/sampleproject/4.0.0/sampleproject-4.0.0-py3-none-any.whl/provenance:
# a real provenance published by another repository (pypa/sampleproject, release.yml).
RECORDED = json.loads((Path(__file__).parent / "fixtures/integrity/sampleproject-4.0.0-py3-none-any.whl.provenance.json").read_text())
WHEEL = "ultra_flow-1.2.0-py3-none-any.whl"


def ours() -> dict:
    """The recorded provenance with our publisher: uf is not on PyPI yet, so no real one exists."""
    data = json.loads(json.dumps(RECORDED))
    data["attestation_bundles"][0]["publisher"].update(repository="a-simeshin/ultra_flow", workflow="release.yml")
    return data


@pytest.fixture
def verify(env, tmp_path, monkeypatch, capsys):  # noqa: F811
    assert cli.main(["lock"]) == 0
    fake_tool(tmp_path / "bin/uvx", """
with open(os.environ["UVX_LOG"], "a") as log:
    log.write(" ".join(sys.argv[1:]) + "\\n")
sys.exit(int(os.environ.get("UVX_EXIT", "0")))
""")
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("UVX_LOG", str(tmp_path / "uvx.log"))
    original = lock._get
    state = {"provenance": ours(), "urls": []}

    def get(url, accept):
        state["urls"].append(url)
        if "/integrity/" in url:
            assert accept == "application/vnd.pypi.integrity.v1+json"
            return json.dumps(state["provenance"])
        return original(url, accept)

    monkeypatch.setattr(lock, "_get", get)
    capsys.readouterr()
    return state


def rows(capsys, name="ultra-flow"):
    cli.main(["doctor", "--json", "--verify"])
    return [r for r in json.loads(capsys.readouterr().out)["checks"] if r["id"] == f"verify {name}"]


def test_valid_provenance_passes(verify, tmp_path, capsys):
    assert [r["status"] for r in rows(capsys)] == ["ok"]
    assert f"https://pypi.org/integrity/ultra-flow/1.2.0/{WHEEL}/provenance" in verify["urls"]
    call = (tmp_path / "uvx.log").read_text()
    assert call == f"pypi-attestations verify pypi --repository https://github.com/a-simeshin/ultra_flow https://pypi.org/simple/ultra-flow/{WHEEL}\n"


def test_provenance_from_another_repository_fails(verify, tmp_path, capsys):
    verify["provenance"] = RECORDED
    [row] = rows(capsys)
    assert row["status"] == "fail"
    assert "published by pypa/sampleproject release.yml, expected a-simeshin/ultra_flow release.yml" in row["detail"]
    assert not (tmp_path / "uvx.log").exists()


def test_failed_signature_check_fails(verify, monkeypatch, capsys):
    monkeypatch.setenv("UVX_EXIT", "1")
    assert [r["status"] for r in rows(capsys)] == ["fail"]


def test_yanked_release_warns(verify, monkeypatch, capsys):
    original = lock.files
    monkeypatch.setattr(lock, "files", lambda name: [dict(f, yanked=True) for f in original(name)])
    assert [r["status"] for r in rows(capsys, "demo-dep")] == ["warn"]
    assert "ok" in [r["status"] for r in rows(capsys)]


def test_mirror_source_relies_on_lock_hashes(verify, monkeypatch, capsys):
    text = Path(".ultra_flow/uf.lock").read_text().replace("https://pypi.org/simple/", "https://mirror.example/simple/")
    Path(".ultra_flow/uf.lock").write_text(text)
    [row] = rows(capsys)
    assert row["status"] == "ok" and "lock hashes are the anchor" in row["detail"]
    assert not any("/integrity/" in u for u in verify["urls"])
