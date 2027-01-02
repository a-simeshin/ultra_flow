from ultra_flow.cli import main


def test_unsupported_runtime_is_not_installed(tmp_path, capsys):
    assert main(["-C", str(tmp_path), "install", "zcode", "--local"]) == 1
    assert "zcode is unsupported: ZCode drops the args of command hooks" in capsys.readouterr().err
    assert not any(tmp_path.iterdir())
