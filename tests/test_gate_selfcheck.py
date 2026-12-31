import pytest

from ultra_flow import modules
from ultra_flow.modules import testing


@pytest.mark.parametrize("m", list(modules.discover().values()), ids=lambda m: m.id)
def test_builtin_modules_pass_their_fixtures(m):
    for fixture in ("fixtures/fail", "fixtures/pass"):
        assert fixture in m.fixtures
        assert (m.path.parent / fixture / "request.json").is_file()
    assert testing.run(m) == []
