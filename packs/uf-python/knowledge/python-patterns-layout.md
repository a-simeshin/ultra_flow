---
type: Reference
title: "Project Layout & Toolchain"
topic: python-patterns-layout
version: 1
tags: [python, python312, build, config]
---
# Part 1: Project Layout & Toolchain

## 1. src/ Layout: required

`src/` layout is Python's equivalent of `src/main/java`. Importing `myservice` requires `pip install -e .`, exposing bugs that "work locally but fail in production".

```
project/
├── pyproject.toml           # central configuration (pom.xml/build.gradle)
├── uv.lock                  # lockfile (uv) or poetry.lock
├── .pre-commit-config.yaml
├── src/
│   └── myservice/
│       ├── __init__.py
│       ├── domain/          # value objects, entities (without I/O!)
│       ├── application/     # use cases, services
│       ├── infrastructure/  # Database, HTTP and queue implementations of protocols
│       ├── api/             # FastAPI/Litestar handlers
│       └── config.py
└── tests/
    ├── unit/
    ├── integration/
    ├── e2e/
    ├── conftest.py
    └── fixtures/
```

**Prohibited:**
- `setup.py`: legacy, absent from modern templates
- `requirements.txt` without a lockfile
- top-level package at repository root
- Mixing `domain/` and `infrastructure/` imports (keep database details out of the domain)

## 2. pyproject.toml: central configuration

One file for dependencies, linting, tests and coverage. Avoid `setup.cfg`, `.flake8`, `tox.ini`, `mypy.ini`.

```toml
[project]
name = "myservice"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115",
    "pydantic>=2.9",
    "pydantic-settings>=2.6",
    "structlog>=24.4",
    "sqlalchemy[asyncio]>=2.0",
    "asyncpg>=0.30",
    "httpx>=0.28",
]

[dependency-groups]
dev = [
    "ruff>=0.8",
    "ty",
    {include-group = "test"},
    "bandit>=1.8",
    "pip-audit>=2.7",
    "pre-commit>=4.0",
]
test = [
    "pytest>=8.3",
    "pytest-asyncio>=0.24",
    "pytest-mock>=3.14",
    "pytest-randomly>=3.16",
    "pytest-xdist>=3.6",
    "pytest-timeout>=2.3",
    "coverage[toml]>=7.6",
    "hypothesis>=6.122",
    "testcontainers>=4.9",
    "respx>=0.22",
    "freezegun>=1.5",
    "polyfactory>=2.18",
    "syrupy>=4.7",
]

[tool.ruff]
line-length = 100
target-version = "py312"
src = ["src", "tests"]

[tool.ruff.lint]
select = ["ALL"]
ignore = [
    "D1",      # B11 keeps documentation in knowledge pages
    "D203",    # one-blank-line-before-class (conflicts with D211)
    "D213",    # multi-line-summary-second-line (conflicts with D212)
    "COM812",  # missing-trailing-comma (conflicts with formatter)
    "ISC001",  # implicit-string-concat (conflicts with formatter)
]

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["S101", "PLR2004", "ANN", "D"]  # assert/magic numbers/annotations OK in tests

[tool.ty.environment]
python-version = "3.12"

[tool.pytest.ini_options]
addopts = "-ra --strict-markers --strict-config"
testpaths = ["tests"]
asyncio_mode = "auto"
xfail_strict = true
markers = [
    "unit: fast tests without I/O",
    "integration: tests with real dependencies (database, HTTP)",
    "e2e: end-to-end tests",
    "slow: tests taking over five seconds",
]

[tool.coverage.run]
branch = true
source = ["src"]
omit = ["src/*/migrations/*", "src/*/__main__.py"]

[tool.coverage.report]
fail_under = 80
show_missing = true
skip_covered = true
exclude_lines = [
    "pragma: no cover",
    "if TYPE_CHECKING:",
    "if __name__ == .__main__.:",
    "@abstractmethod",
    "raise NotImplementedError",
    "\\.\\.\\.",
]
```

## 3. Toolchain conventions

Run the pack commands in the project's synced environment. Keep Ruff, ty,
Bandit and pytest in the development dependency group and commit the lockfile.
Use the team's configured mypy or Pyright provider when it already owns type
checking. Resolve library APIs through Context7 at the project's locked versions.

Ruff formats changed files on edit. At task end, Ruff checks lint rules, ty
checks types and Bandit blocks high-severity findings. The default audit
targets `src/`. Adjust it for a different source layout. Both pytest checks
write JUnit XML. The fast check stops at the first failure.

## 4. Documentation and directives

With B11 enabled, keep explanations in the knowledge base and disable Ruff's
`D1xx` missing-docstring rules for the affected paths. Python's standard
library provides `tokenize` for `#` comments and `ast` for docstrings.

Preserve a first-line `#!`, a first- or second-line `# -*- coding` declaration,
and the directives `# type: ignore`, `# noqa` and `# pragma: no cover` where
required. Preserve inline script metadata from `# /// script` through the
closing `# ///`.
