---
type: Reference
title: "pytest Configuration"
topic: python-testing-config
version: 2
tags: [python, python312, testing, config]
---
# pytest Configuration

## Native TOML and strict mode

Since pytest 9 the settings live in `[tool.pytest]` with native TOML types;
`[tool.pytest.ini_options]` still works, but not both at once. Turn on
`strict = true`: it rejects unknown config keys, unregistered markers,
duplicate parametrize ids and xfail tests that pass. Enable it only with
pytest locked in `uv.lock`, because a new pytest release can add checks to
strict mode and break an unpinned CI.

```toml
[tool.pytest]
strict = true
testpaths = ["tests"]
filterwarnings = [
    "error",
    # one line per third-party warning you cannot fix, with its module
    "ignore::DeprecationWarning:some_vendor_lib.*",
]
markers = ["integration: needs Docker (testcontainers)"]
```

`filterwarnings = ["error"]` turns deprecations in your code into failures
the day a dependency announces them, not the day it removes the API. Ignore
only named third-party warnings, never a whole category.

Keep the cache provider enabled: `--lf`, `--ff` and
`pytest-randomly`'s `--randomly-seed=last` read it.

## Test dependencies

Test tools go in the `test` PEP 735 dependency group shown in the layout
page, not in `[project.optional-dependencies]`: they are not an installable
extra of the package. Versions come from `uv.lock`, not from lower bounds in
prose. Prefer time-machine over freezegun for new code: it patches time at
the C layer in constant time, while freezegun scans every loaded module on
each freeze.

## One conftest per test level

```
tests/
├── conftest.py          # settings, app, HTTP client
├── unit/conftest.py     # fakes for ports
├── integration/conftest.py  # testcontainers, engine, db_session
└── e2e/conftest.py      # full stack
```

Fixtures that start containers belong in `integration/conftest.py` so a
unit run never needs Docker. The root conftest uses the same database engine
as production (Postgres in a container), never SQLite as a stand-in; see the
integration page.
