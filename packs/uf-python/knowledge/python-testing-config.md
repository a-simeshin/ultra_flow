---
type: Reference
title: "pytest Configuration"
topic: python-testing-config
version: 1
tags: [python, python312, testing, config]
---
# Part 2: pytest Configuration

## 7. pyproject.toml: pytest settings

```toml
[tool.pytest.ini_options]
addopts = [
    "-ra",                  # show reasons skip/xfail
    "--strict-markers",     # a typo like @pytest.mark.unti raises an error instead of a skip
    "--strict-config",      # configuration typos raise errors
    "--showlocals",         # show local variables on failure
    "-p", "no:cacheprovider",
]
testpaths = ["tests"]
asyncio_mode = "auto"        # async tests without @pytest.mark.asyncio
xfail_strict = true          # xfail that unexpectedly passes raises an error
log_cli = true
log_cli_level = "WARNING"
markers = [
    "unit: fast tests without I/O",
    "integration: tests with real dependencies (database, HTTP)",
    "e2e: end-to-end tests",
    "slow: tests taking over five seconds",
]
filterwarnings = [
    "error",                                            # warning → error
    "ignore::DeprecationWarning:pkg_resources.*",       # external libraries
]
```

**What each flag does:**
- `--strict-markers`: `@pytest.mark.untegration` (typo) raises an error instead of going unnoticed.
- `--strict-config`: unknown option in `pyproject.toml` raises an error.
- `xfail_strict=true`: An unexpected pass fails the run so you can remove obsolete `xfail` markers.
- `filterwarnings=["error"]`: DeprecationWarning fails the test to prevent code decay.

## 8. conftest.py: hierarchy

Use one conftest.py per level. Keep files small.

```
tests/
├── conftest.py             # shared: settings, app, client
├── unit/
│   ├── conftest.py         # service mocks
│   └── services/
│       └── test_*.py
├── integration/
│   ├── conftest.py         # database fixtures via testcontainers
│   ├── api/
│   │   └── test_*.py
│   └── repositories/
│       └── test_*.py
└── e2e/
    └── conftest.py         # full stack
```

```python
# tests/conftest.py: root
import pytest
from collections.abc import AsyncIterator
from httpx import ASGITransport, AsyncClient

from myservice.api import create_app
from myservice.config import Settings


@pytest.fixture(scope="session")
def settings() -> Settings:
    """Test settings."""
    return Settings(
        database_url="sqlite+aiosqlite:///:memory:",
        secret_key="test-secret",
        debug=True,
    )


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    """HTTP-client for testing API."""
    app = create_app()
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac


# tests/integration/conftest.py: real database fixtures
@pytest.fixture(scope="session")
def postgres_container():
    """PostgreSQL via testcontainers, one per session."""
    from testcontainers.postgres import PostgresContainer
    with PostgresContainer("postgres:16-alpine") as container:
        yield container


# tests/integration/api/conftest.py: API test fixtures
@pytest.fixture
async def auth_headers(client: AsyncClient) -> dict[str, str]:
    """Authorization headers for protected endpoints."""
    response = await client.post(
        "/auth/login",
        json={"email": "test@test.com", "password": "secret"},
    )
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
```
