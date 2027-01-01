---
type: Reference
title: "Project Layout & Toolchain"
topic: python-patterns-layout
version: 1
tags: [python, build, config]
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

[project.optional-dependencies]
dev = [
    "ruff>=0.8",
    "pyright>=1.1.390",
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
    "D203",    # one-blank-line-before-class (conflicts with D211)
    "D213",    # multi-line-summary-second-line (conflicts with D212)
    "COM812",  # missing-trailing-comma (conflicts with formatter)
    "ISC001",  # implicit-string-concat (conflicts with formatter)
]

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["S101", "PLR2004", "ANN", "D"]  # assert/magic numbers/annotations OK in tests

[tool.pyright]
include = ["src", "tests"]
strict = ["src"]
pythonVersion = "3.12"
reportMissingTypeStubs = "error"
reportImplicitOverride = "error"
reportUnknownParameterType = "error"
reportUnknownMemberType = "warning"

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

## 3. Toolchain Stack

| Purpose | Tool | Java equivalent |
|---|---|---|
| Dependency manager | **uv** (or Poetry/PDM) | Maven/Gradle |
| Linter and formatter | **Ruff** | Checkstyle + Spotless |
| Static analyzer | **Pyright** (strict) | SpotBugs / ErrorProne |
| Security | **Bandit** + **pip-audit** | OWASP Dependency-Check |
| Tests | **pytest** | JUnit 5 |
| Coverage | **coverage.py** | JaCoCo |
| Property-based | **Hypothesis** | jqwik |
| Containers in tests | **testcontainers-python** | Testcontainers |
| Pre-commit gate | **pre-commit** | Git hooks + Husky |

**Ruff replaces** flake8, isort, pylint, pyupgrade, autoflake, pep8-naming, pydocstyle, eradicate and bugbear. One binary, about 50× faster.

## 4. Pre-commit Configuration

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.8.4
    hooks:
      - id: ruff
        args: [--fix, --exit-non-zero-on-fix]
      - id: ruff-format

  - repo: https://github.com/RobertCraigie/pyright-python
    rev: v1.1.390
    hooks:
      - id: pyright

  - repo: https://github.com/PyCQA/bandit
    rev: 1.8.0
    hooks:
      - id: bandit
        args: [-c, pyproject.toml]
        additional_dependencies: ["bandit[toml]"]
```
