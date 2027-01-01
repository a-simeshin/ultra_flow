---
type: Reference
title: "Project Layout & Toolchain"
topic: python-patterns-layout
version: 3
tags: [python, python312, build, config]
---
# Project Layout & Toolchain

Layout (src layout, one `pyproject.toml`, PEP 735 dependency groups, a
committed `uv.lock`) follows the uv and PyPA guides (Context7: uv projects).
This page covers how the stack meets uf's gates.

## The pack's commands

Run them in the project's synced environment (`uv sync`), with Ruff, ty,
Bandit and pytest in the dev or test dependency group, so the lockfile
controls their versions. Ruff formats changed files on edit. At task end
Ruff lints, ty checks types (or the team's mypy or Pyright, if it already
owns typing) and Bandit blocks high-severity findings in `src/`; adjust the
audit path for another layout. Both pytest checks write JUnit XML to
`junit.xml`; the fast check stops at the first failure.

## B11 comments and the directives to keep

With B11, explanations live in the knowledge base, so ignore Ruff's `D1`
missing-docstring rules for the affected paths. The stack's tokenizer reads
`#` comments and the `ast` module reads docstrings. Comment cleanup must
preserve a first-line `#!`, a first- or second-line `# -*- coding`
declaration, `# type: ignore`, `# noqa` and `# pragma: no cover` where they
are needed, and the PEP 723 inline script metadata block from `# /// script`
through the closing `# ///`.
