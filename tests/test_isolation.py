import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_dev_session_loads_no_product_hooks():
    """Development isolation rule 1: the product under construction never gates the session that builds it."""
    for name in ("settings.json", "settings.local.json"):
        path = ROOT / ".claude" / name
        if path.exists():
            assert "hooks" not in json.loads(path.read_text()), f".claude/{name} must not carry hooks"
    assert not (ROOT / ".gigacode").exists()
