# Ultra Flow v2: rules for agents working on this repo

Ultra Flow v2 is rebuilt from scratch on `main`. v1 is frozen on the `v1`
branch; `install.sh`, `uninstall.sh`, the READMEs and `docs/` still describe
and install v1 until v2 replaces them.

## Where things are

- `docs/backlog.md`: the groomed backlog, owner decisions and epic order. It is
  the source of truth for what to build; read the epic before working on it.
- `src/ultra_flow/`: the `uf` package (stdlib only for hooks).
- `src/ultra_flow/adapters/<runtime>/`: per-runtime hook wiring;
  `src/ultra_flow/runtimes/*.toml`: verified
  runtime facts.
- `bench/live.py`: live sandbox against real runtimes (`claude`, `gigacode`).
- `tests/`: pytest; `tests/fixtures/events/` holds recorded hook events.

## Checks

```bash
uv run ruff check .
uv run pytest -q
```

CI (`.github/workflows/ci.yml`) runs both. A change is done when CI is green.

Every branch and tag is mirrored to GitVerse (`gitverse.ru/saddecember/ultra_flow`,
`.github/workflows/gitverse-mirror.yml`), which runs the Linux half of CI from
`.gitverse/workflows/ci.yml` daily on `main` and on manual start (GitVerse CI/CD
tab, workflow `ci`, button "Запустить", pick the branch). When GitHub Actions is down or blocked, a
green GitVerse run of the same commit counts as green CI; push the branch there
with `git push git@gitverse.ru:saddecember/ultra_flow.git <branch>` first if the
mirror could not run. A change to `ci.yml` steps is mirrored in the GitVerse file.

## Rules

- All documentation is in English only: `docs/`, reference files, flow
  prompts, comments in configuration. Commit messages, PR titles and
  descriptions, and branch names are in English.
- The README exists in three versions: `README.md` (English), `README.ru.md`
  (Russian), `README.zh-CN.md` (Simplified Chinese). A change to one is
  mirrored in the other two in the same PR, and each links to the other two.
- Principle labels in documentation are A1-A6, B1-B11, T1-T14.
- Never use the em dash character; use a colon, commas, parentheses or a new
  sentence instead.
- A gate test must fail when the gate is disabled; prove it once.
- `gh` needs `--repo a-simeshin/ultra_flow` unless `gh repo set-default` is set:
  the fork's parent is `disler/claude-code-hooks-mastery`.
- This repo carries no product hooks in `.claude/`: the dev session must not be
  gated by the product under construction. Test the product through
  `bench/live.py` and the adapters, never by installing it here.

## Autonomous development through GitHub

The backlog lives in GitHub issues: one milestone per epic in execution order
(`01 E8` ... `12 E7`), one tracking issue per epic (label `epic`), and task
issues titled `E8-01: ...` with labels `epic:<id>`, `size:<S|M>`,
`executor:<claude|codex>` and `blocked` while dependencies are open. The
`**Depends on:**` line of each task is the dependency graph.

The loop works in batches: CI is slow (about 30 minutes, macOS is the
bottleneck), so it runs once per batch, not once per task.

1. `python3 dev/next_issue.py --sync` lists the ready tasks; take several that
   do not depend on each other (typically 5 to 10) into one batch.
2. Label them `status:in-progress`; one branch `batch-<NN>` from `main` in one
   worktree.
3. Implement exactly each issue scope, one commit per task, titled with its key
   (`E8-01: ...`). `executor:claude` tasks are done by Claude Code itself;
   `executor:codex` tasks are delegated to Codex with the issue body as the
   brief, on their own branch from the batch head, and checked by artifact
   (diff, tests, `git status --porcelain` empty) before they are merged into
   the batch branch.
4. Run the checks locally after each task (`ruff`, `pytest`); a red task is
   fixed before the next one starts. Live bench scenarios run locally too.
5. Open one PR for the batch: a `Closes #<n>` line for every task and, per
   task, the acceptance checklist ticked with evidence (commands and their
   results).
6. Wait for CI. Red means fix, not report. Merge when green. CI runs on pull
   requests only; a merged PR was already tested on its merge ref.
7. Tick the tasks in their epic tracking issues; close an epic when every task
   is closed. Start the next batch.

If a task turns out wrong or too big, edit or split the issue (keeping its key
prefix) before writing code, and say why in a comment. Decisions not covered
by `docs/backlog.md` are taken with the most reversible default and recorded
in the PR description.
