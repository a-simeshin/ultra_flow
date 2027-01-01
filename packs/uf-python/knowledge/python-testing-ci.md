---
type: Reference
title: "CI & Quality Gates"
topic: python-testing-ci
version: 2
tags: [python, python312, testing, ci]
---
# CI & Quality Gates

## Gate new code, not history

Require 80 percent branch coverage overall and 90 percent on the lines the
pull request changes, with diff-cover. A global bar alone either blocks work
on legacy modules or lets new code ship untested as long as the average
holds. diff-cover compares against `origin/main`, so the CI checkout must
fetch that branch, or diff-cover stops with "unknown revision".

```toml
[tool.coverage.run]
branch = true
source = ["src"]

[tool.coverage.report]
fail_under = 80
exclude_also = ["if TYPE_CHECKING:"]
```

Use `exclude_also`, which adds to coverage's default exclusions;
`exclude_lines` replaces them and silently drops `pragma: no cover`.

## The gate

Run the pack's own commands in this order, cheapest first, and fail fast:

1. `ruff check` and `ruff format --check`
2. `ty check`
3. `bandit` (the pack's audit command) and `pip-audit`
4. `pytest --cov --cov-report=xml` (unit, then `-m integration` on a runner
   with Docker)
5. `diff-cover coverage.xml --fail-under=90`

Coverage needs pytest-cov in the `test` group: it combines data from
xdist workers, which plain `coverage run` does not do without extra setup.

## Parallel and random order are defaults, not options

Run with pytest-xdist and pytest-randomly from the start. A test that fails
only in parallel or in another order depends on shared state: fix the test,
do not disable the plugin. Reproduce with the printed seed or
`--randomly-seed=last`; pytest-randomly also reseeds `random`, Faker and
polyfactory per test, so generated data repeats with the seed.

Trade-off: each xdist worker runs session fixtures on its own, so every
worker starts its own database container. That costs a few seconds per
worker and isolates workers from each other; sharing one container across
workers needs a file lock and per-worker databases, which is worth it only
when container start dominates the run.
