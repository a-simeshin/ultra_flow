# Ultra Flow v2: rules for agents working on this repo

Ultra Flow v2 is rebuilt from scratch on `main`. v1 is frozen on the `v1`
branch; `install.sh`, `uninstall.sh`, the READMEs and `docs/` still describe
and install v1 until v2 replaces them.

## Where things are

- `docs/backlog.md`: the groomed backlog, owner decisions and epic order. It is
  the source of truth for what to build; read the epic before working on it.
- `src/ultra_flow/`: the `uf` package (stdlib only for hooks).
- `adapters/<runtime>/`: per-runtime hook wiring; `runtimes/*.toml`: verified
  runtime facts.
- `bench/live.py`: live sandbox against real runtimes (`claude`, `gigacode`).
- `tests/`: pytest; `tests/fixtures/events/` holds recorded hook events.

## Checks

```bash
uvx ruff@0.17.8 check .
uvx pytest@9.2.0 -q
```

CI (`.github/workflows/ci.yml`) runs both. A change is done when CI is green.

## Rules

- Repo text (code, docs, commits, PRs) is in English. READMEs are mirrored in
  every language present.
- Never write the em dash character.
- A gate test must fail when the gate is disabled; prove it once.
- `gh` needs `--repo a-simeshin/ultra_flow` unless `gh repo set-default` is set:
  the fork's parent is `disler/claude-code-hooks-mastery`.
- This repo carries no product hooks in `.claude/`: the dev session must not be
  gated by the product under construction. Test the product through
  `bench/live.py` and the adapters, never by installing it here.
