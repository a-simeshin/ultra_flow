---
name: uf-read
description: Find an OKF project page, review prior decisions and notes, or search the user's wiki by tag or text.
---

## Locate the wiki

Read the user TOML file in the user's home directory under
`.config/ultra_flow/config.toml` or at `%APPDATA%\ultra_flow\config.toml` on
Windows. If set, `XDG_CONFIG_HOME` replaces the configuration directory
above `ultra_flow`. Use the first nonblank path in this order.

1. `knowledge.user_base` (the `user_base` entry under `[knowledge]`).
2. The existing top-level `okf_path` setting.
3. The `OKF_BASE` environment variable.

If none is set, ask once for the absolute wiki directory and reuse the answer
as BASE. With uf installed, run `uf config set okf_path "<BASE>" --user`
inside a uf project. Follow any approval prompt and verify the user file
before reporting that the path was saved. If uf is absent or saving fails,
use the answer for this session and explain how to set `OKF_BASE`.
Verify that BASE is the intended wiki directory before proceeding.

## Find and read relevant pages

- For project context, follow `index.md` and category indexes to
  `<category>/<project>.md`. Read it alongside `knowledge/<project>-notes.md`
  and any linked notes. If an index is missing, search for the project name.
- For a tag search, resolve the term in `tags.md`. Match the canonical tag
  exactly in Markdown front matter, checking both inline lists and indented
  list items. A mention in the body alone does not count.
- For text search, search Markdown files recursively under BASE for the
  literal phrase, ignoring case. Read matching sections in context.

Cite the relative page paths and headings. Flag missing pages or conflicting
notes and check time-sensitive claims against the current project.
