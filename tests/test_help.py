import os
import subprocess
import sys
import zipfile
from pathlib import Path

from ultra_flow import render


def test_offline_wheel(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("UF_OFFLINE", "1")
    subprocess.run(["uv", "build", "--out-dir", str(tmp_path)], check=True)
    with zipfile.ZipFile(next(tmp_path.glob("*.whl"))) as wheel:
        pages = {f"ultra_flow/{p.as_posix()}" for lang in ("en", "ru", "zh") for p in Path("docs", lang).rglob("*.md")}
        assert pages and {p for p in wheel.namelist() if p.startswith("ultra_flow/docs/")} == pages
        wheel.extractall(tmp_path)
    result = subprocess.run(
        [sys.executable, "-m", "ultra_flow.cli", "help", "approve"], cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(tmp_path)}, capture_output=True, text=True, check=True,
    )
    assert "/ultra_flow:approve <change>" in result.stdout
    assert "https://a-simeshin.github.io/ultra_flow/" in result.stdout


def test_help_in_all_adapters():
    for runtime, files in render.render_all().items():
        assert any("uf help" in text for text in files.values()), runtime


def test_language_and_sections(tmp_path, monkeypatch, capsys):
    from ultra_flow import cli, config, help_cli

    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    config.user_file().parent.mkdir()
    config.user_file().write_text('[language]\nchat = "ru"\n')
    monkeypatch.setattr(help_cli, "DOCS", tmp_path)
    for lang in ("en", "ru"):
        page = tmp_path / lang / "how-to" / "setup.md"
        page.parent.mkdir(parents=True)
        page.write_text(f"# Setup\n{lang}\n## Install\nSteps\n### Details\nMore\n## Finish\nDone\n")
    (tmp_path / "en/index.md").write_text("# Overview\nWelcome\n")

    assert cli.main(["help", "SETUP"]) == 0
    output = capsys.readouterr().out
    assert "# Setup\nru" in output and output.endswith("/ultra_flow/ru/how-to/setup/\n")
    assert cli.main(["help", "install", "--lang", "en"]) == 0
    assert capsys.readouterr().out == f"## Install\nSteps\n### Details\nMore\n\n{help_cli.SITE}how-to/setup/\n"
    for args in (["help"], ["help", "overview"], ["help", "--lang", "../"]):
        assert cli.main(args) == 0
        assert capsys.readouterr().out == f"# Overview\nWelcome\n\n{help_cli.SITE}\n"
    assert cli.main(["help", "Steps"]) == 1
    assert "no documentation" in capsys.readouterr().err
