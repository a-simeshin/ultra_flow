import json
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PLUGINS = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())["plugins"]


def test_marketplace_entries():
    sources = {entry["name"]: entry["source"] for entry in PLUGINS}
    assert len(sources) == len(PLUGINS)
    assert sources["ultra_flow"] == "./src/ultra_flow/adapters/claude-code"
    assert sources["okf-wiki"] == "./plugins/okf-wiki"
    for name in ("uf-java", "uf-spring-boot", "uf-python", "uf-react", "uf-fastapi", "uf-flask", "uf-django", "uf-rust", "uf-tokio", "uf-c", "uf-cpp", "uf-terraform", "uf-shell", "uf-csharp", "uf-aspnetcore", "uf-php", "uf-laravel", "uf-symfony", "uf-kotlin", "uf-android", "uf-ktor", "uf-pydata", "uf-pyspark", "uf-airflow", "uf-ruby", "uf-rails", "uf-swift", "uf-swiftui", "uf-dart", "uf-flutter", "uf-express", "uf-nestjs", "uf-svelte", "uf-react-native", "uf-angular", "uf-vue", "uf-nextjs"):
        assert sources[name] == f"./packs/{name}"


@pytest.mark.parametrize("entry", PLUGINS, ids=lambda entry: entry["name"])
def test_marketplace_versions(entry):
    source = entry["source"]
    assert source.startswith("./") and ".." not in source
    root = ROOT / source
    plugin = json.loads((root / ".claude-plugin/plugin.json").read_text())
    assert plugin["name"] == entry["name"]
    assert plugin["version"] == entry["version"]
    if source.startswith("./packs/"):
        pack = tomllib.loads((root / "pack.toml").read_text())
        assert pack["name"] == entry["name"]
        assert pack["version"] == entry["version"]
