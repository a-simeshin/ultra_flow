---
type: Reference
title: "CI & Quality Gates"
topic: python-testing-ci
version: 1
tags: [python, python312, testing, ci]
---
# Part 11: CI & Quality Gates

## 38. Coverage with branch

```toml
[tool.coverage.run]
branch = true                              # branch coverage, beyond line
source = ["src"]
omit = [
    "src/*/migrations/*",
    "src/*/__main__.py",
]

[tool.coverage.report]
fail_under = 80                            # CI fails if < 80%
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

```bash
# Run locally with a report
pytest --cov --cov-report=term-missing

# HTML report
pytest --cov --cov-report=html
open htmlcov/index.html

# CI gate
pytest --cov --cov-fail-under=80
```

## 39. diff-cover: coverage on changed lines PR

100% coverage of legacy code may be unrealistic. Cover all new code.

```bash
# Coverage only for lines changed in PR
diff-cover coverage.xml --compare-branch=main --fail-under=90
```

In CI, require 80% overall and 90% on changed lines.

## 40. Parallel execution: pytest-xdist

```bash
# Run in parallel by number of CPU
pytest -n auto

# Explicit worker count
pytest -n 4
```

⚠️ Parallel failures can reveal shared state. Fix test dependencies and keep xdist enabled.

## 41. pytest-randomly: random order

Randomize test order to reveal order dependencies.

```toml
[project.optional-dependencies]
test = ["pytest-randomly>=3.16"]
```

```bash
# Use the seed printed in the output to reproduce a failure
pytest -p randomly --randomly-seed=12345
```

## 42. pytest-timeout: prevent hangs

```toml
[tool.pytest.ini_options]
timeout = 60                # global timeout of 60 seconds
timeout_method = "thread"
```

```python
# Locally for a specific test
@pytest.mark.timeout(5)
async def test_quick_response():
    ...

# Disable timeout (e.g. for slow integration)
@pytest.mark.timeout(0)
async def test_long_migration():
    ...
```

## 43. Markers: filtering

```python
@pytest.mark.unit
def test_calculate_tax(): ...

@pytest.mark.integration
async def test_full_order_flow(): ...

@pytest.mark.slow
@pytest.mark.integration
async def test_database_migration(): ...

@pytest.mark.e2e
async def test_browser_checkout_flow(): ...
```

```bash
# Run by marker
pytest -m unit                          # fast only
pytest -m "integration and not slow"    # integration exclude slow tests
pytest -m "not e2e"                     # everything except e2e
pytest -m "unit or integration"         # unit + integration
```

## 44. CI gate: minimum requirements

For every PR (`.github/workflows/ci.yml` or equivalent):

```yaml
- name: Lint
  run: ruff check --no-fix

- name: Format
  run: ruff format --check

- name: Type check
  run: pyright

- name: Security
  run: |
    bandit -r src/ -ll
    pip-audit

- name: Unit tests
  run: pytest -m "not integration and not e2e" --cov --cov-fail-under=80

- name: Integration tests
  run: pytest -m integration

- name: Coverage diff
  run: diff-cover coverage.xml --compare-branch=origin/main --fail-under=90
```
