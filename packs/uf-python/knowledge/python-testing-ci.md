---
type: Reference
title: "pytest Configuration & CI Gates"
topic: python-testing-ci
version: 4
tags: [python, python312, testing, ci, config]
---
# pytest Configuration & CI Gates

## Strict by default, pinned

Set `strict = true` and `filterwarnings = ["error"]` in `[tool.pytest]`,
neither of which is pytest's default, with pytest locked in `uv.lock`
(Context7: pytest strict, filterwarnings). Warnings as errors surface a
dependency's deprecation the day it is announced; ignore only named
third-party warnings, never a category. Keep the cache provider on: `--lf`
and `--randomly-seed=last` read it.

## Gate new code, not history

Require 80 percent branch coverage overall and 90 percent on changed lines
with diff-cover. A global bar alone either blocks work on legacy modules or
lets new code ship untested while the average holds. diff-cover compares
against `origin/main`: a CI checkout without that ref stops with "unknown
revision", so fetch it first.

Order the gate cheapest first: `ruff check` and `ruff format --check`, `ty
check`, Bandit and `pip-audit`, `pytest --cov` (integration tests on a runner
with Docker), then `diff-cover coverage.xml --fail-under=90`.

## Parallel and random order from the start

Install pytest-xdist and pytest-randomly on day one. A test that fails only
in parallel or in another order depends on shared state: fix the test, not
the plugin. Each xdist worker starts its own database container; share one
(Context7: pytest-xdist session fixtures once) only when container start
dominates the run.
