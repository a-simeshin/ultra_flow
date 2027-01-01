---
name: uf-knowledge
description: Guide analyst research, prepare the builder prompt and record lessons after a build, DIVERGENCE or a human correction.
---
Run `uf context --wiki-status` before research or recording lessons. If
absent, skip both steps and show this line once per change:
`okf-wiki absent: skipped wiki research and lesson recording.`
Task context and the change report still apply.

## Analyst

When okf-wiki is available, follow these research instructions.

During research, use the okf-wiki read skill to check the project page,
notes and relevant topics. Run `uf context --tags <tags> --json` with
comma-separated topic tags. Cite the page IDs (source and path) behind
each decision in proposal.md. Keep provider diagnostics for the change report.

Run `uf slot show analyst.research` and follow its output.

## Builder prompt

For each task, the orchestrator runs
`uf context --task <change>/<task> --budget <n>` with the task's token budget.
Pass only stdout as the builder's knowledge, preserving every provenance
line. Do not pass research notes, other tasks' pages or stderr. The builder
must not search the wiki independently.

## Change report

Collect stderr from each task and the analyst's JSON results and warnings.
List overrides, overflow, unavailable providers and stale pages by task or
research step. Include source and path for pages. Repeat provider failures
in the Next block. Never include internal page bodies in the report.

## Orchestrator

After the build and after each DIVERGENCE or human correction, if B10 is
enabled and okf-wiki is available, record what happened and how to prevent
a repeat. Use the okf-wiki write skill to write a tagged lesson under
`.ultra_flow/knowledge/` by default. Use that directory as BASE, update
its tags.md and validate locally with `--no-push`.

For a cross-project lesson, show the proposed text and user base destination
in the Next block. Write to the user base only after explicit human approval.
For Context7, corporate systems or the bundle, draft text for the human to
submit. Never write to those sources.
