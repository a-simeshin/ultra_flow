import hashlib
import json
import tomllib
from pathlib import Path

import pytest

from ultra_flow import cli, lock, packs

PACK = Path(__file__).parent / "fixtures/packs/acme-rules"
SHA = {"ultra-flow": "a" * 64, "demo-dep": "b" * 64}


def dist(site: Path, name: str, version: str, requires=(), tag="py3-none-any") -> None:
    module = site / name.replace("-", "_")
    module.mkdir(parents=True)
    (module / "__init__.py").write_text(f"NAME = {name!r}\n")
    info = site / f"{name.replace('-', '_')}-{version}.dist-info"
    info.mkdir()
    (info / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n"
                                   + "".join(f"Requires-Dist: {r}\n" for r in requires))
    (info / "WHEEL").write_text(f"Wheel-Version: 1.0\nTag: {tag}\n")
    (info / "INSTALLER").write_text("uv\n")
    rows = []
    for path in (module / "__init__.py", info / "METADATA", info / "WHEEL", info / "INSTALLER"):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        rows.append(f"{path.relative_to(site).as_posix()},sha256={digest},{path.stat().st_size}")
    rows += ["../../../bin/uf,sha256=script,10", f"{info.name}/RECORD,,"]
    (info / "RECORD").write_text("\n".join(rows) + "\n")


@pytest.fixture
def env(tmp_path, monkeypatch):
    site = tmp_path / "site"
    dist(site, "ultra-flow", "1.2.0", ["demo-dep>=1", "absent-dep; sys_platform == 'nowhere'", "extra-dep; extra == 'dev'"])
    dist(site, "demo-dep", "3.0", tag="cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64")
    monkeypatch.syspath_prepend(str(site))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.delenv("UV_DEFAULT_INDEX", raising=False)
    monkeypatch.delenv("UV_INDEX_URL", raising=False)
    monkeypatch.delenv("PIP_INDEX_URL", raising=False)
    Path(".ultra_flow").mkdir()
    index = {
        "ultra-flow": {"files": [
            {"filename": "ultra_flow-1.2.0.tar.gz", "url": "ultra_flow-1.2.0.tar.gz", "hashes": {"sha256": "c" * 64}},
            {"filename": "ultra_flow-1.2.0-py3-none-any.whl", "url": "ultra_flow-1.2.0-py3-none-any.whl",
             "hashes": {"sha256": SHA["ultra-flow"]}}]},
        "demo-dep": {"files": [
            {"filename": "demo_dep-3.0-cp312-cp312-win_amd64.whl", "url": "w.whl", "hashes": {"sha256": "d" * 64}},
            {"filename": "demo_dep-3.0-cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64.whl", "url": "l.whl",
             "hashes": {"sha256": SHA["demo-dep"]}}]},
    }
    monkeypatch.setattr(lock, "_get", lambda url, accept: json.dumps(index[url.rstrip("/").rsplit("/", 1)[-1]]))
    return site


def doctor(capsys) -> dict:
    capsys.readouterr()
    cli.main(["doctor", "--json"])
    return next(r for r in json.loads(capsys.readouterr().out)["checks"] if r["id"] == "lock")


def test_lock_pins_wheels_and_packs_stay_third_party(env, capsys):
    assert cli.main(["pack", "add", str(PACK)]) == 0
    assert cli.main(["lock"]) == 0
    data = tomllib.loads(Path(".ultra_flow/uf.lock").read_text())
    assert data["schema_version"] == 1
    assert {(p["name"], p["version"], p["sha256"], p["third_party"]) for p in data["package"]} == {
        ("ultra-flow", "1.2.0", SHA["ultra-flow"], False), ("demo-dep", "3.0", SHA["demo-dep"], True)}
    assert data["packs"][0]["name"] == "acme-rules" and data["packs"][0]["third_party"] is True
    assert cli.main(["pack", "remove", "acme-rules"]) == 0  # rewriting the packs keeps the pinned wheels
    assert len(tomllib.loads(Path(".ultra_flow/uf.lock").read_text())["package"]) == 2
    capsys.readouterr()
    assert cli.main(["lock", "--requirements"]) == 0
    assert f"ultra-flow==1.2.0 --hash=sha256:{SHA['ultra-flow']}\n" in capsys.readouterr().out
    assert doctor(capsys)["status"] == "ok"


def test_doctor_fails_naming_the_package_whose_files_differ(env, capsys):
    assert cli.main(["lock"]) == 0
    (env / "demo_dep/__init__.py").write_text("swapped = True\n")
    record = env / "demo_dep-3.0.dist-info/RECORD"
    record.write_text(record.read_text().replace("demo_dep/__init__.py,sha256=", "demo_dep/__init__.py,sha256=0"))
    row = doctor(capsys)
    assert row["status"] == "fail"
    assert f"demo-dep 3.0: installed files differ from the locked wheel sha256 {SHA['demo-dep']}" in row["detail"]
    assert "ultra-flow" not in row["detail"]
    assert "--require-hashes" in row["fix"]


def test_doctor_fails_on_version_drift_and_a_missing_package(env, capsys):
    assert cli.main(["lock"]) == 0
    text = Path(".ultra_flow/uf.lock").read_text().replace('version = "3.0"', 'version = "2.9"')
    Path(".ultra_flow/uf.lock").write_text(text + '\n[[package]]\nname = "gone"\nversion = "1"\nsha256 = "x"\n')
    detail = doctor(capsys)["detail"]
    assert "demo-dep: locked 2.9, installed 3.0" in detail and "gone: not installed" in detail


def test_html_simple_index(monkeypatch):
    page = '<a href="../../files/demo_dep-3.0-py3-none-any.whl#sha256=abc" data-yanked="">demo_dep-3.0-py3-none-any.whl</a>'
    monkeypatch.setenv("UV_DEFAULT_INDEX", "https://mirror.example/simple")
    monkeypatch.setattr(lock, "_get", lambda url, accept: page)
    assert lock.files("Demo_Dep") == [{"filename": "demo_dep-3.0-py3-none-any.whl", "sha256": "abc", "yanked": True,
                                       "url": "https://mirror.example/files/demo_dep-3.0-py3-none-any.whl"}]


def test_no_wheel_for_the_installed_tag(env):
    import importlib.metadata as md

    with pytest.raises(ValueError, match="no matching wheel"):
        lock.wheel(md.distribution("demo-dep"), [{"filename": "demo_dep-3.0-cp312-cp312-win_amd64.whl"}])


def test_packs_lock_without_packages_is_unchanged(tmp_path):
    packs.write_lock(tmp_path, {})
    assert tomllib.loads((tmp_path / "uf.lock").read_text()) == {"schema_version": 1}
