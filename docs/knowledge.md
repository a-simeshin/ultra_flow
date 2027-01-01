# OKF page selection for `uf context`

OKF 0.2 does not define section-level tags. Each concept is one Markdown
file (§4). Its front matter carries `tags` (§4.1), and headings only structure
the body (§4.2). The injector therefore selects whole pages. The later wiki
migration must split independently selectable notes from
`knowledge/<project>-notes.md` into separate files.

The backlog cites v0.1, but the recent history of `SPEC.md` contains no
v0.1 revision. This decision uses [OKF 0.2, revision
`8a8ff87bfd3847c34c9ddd4fbfd9296be2aee4a3`](https://github.com/GoogleCloudPlatform/open-knowledge-format/blob/8a8ff87bfd3847c34c9ddd4fbfd9296be2aee4a3/SPEC.md)
(§12). Section 4.1 permits producers to add keys and requires consumers
to accept unknown fields.

| Key | OKF status | Use in uf |
| --- | --- | --- |
| `tags` | Recommended list of strings (§4.1) | Select a page when the task includes all its tags. |
| `topic` | Producer extension | Group competing pages by topic for source priority. Fall back to the tag set. |
| `enforce` | Producer extension | When true, protect internal rules from user overrides. Project exceptions require human approval. |
| `version` | Producer extension | Identify the source revision of an injected page for provenance. |
| `timestamp` | Legacy field (§13.1) | Track provenance and freshness when `generated` is absent. Otherwise use `generated.at` (§5.2). |

In `tests/fixtures/okf/`, `valid.md` exercises the legacy timestamp fallback.
`invalid.md` omits `type`, violating the non-empty type requirement (§4.1,
§11 item 2).

## Reindexing an OKF base

Run `python plugins/okf-wiki/tools/okf_reindex.py BASE --no-push` to rebuild
category indexes and check the base locally. To omit `BASE`, set the top-level
`okf_path` string in the Ultra Flow user config (`~/.config/ultra_flow/config.toml`
by default on Unix).

Keep the dictionary in `tags.md` at the base root. Use canonical tags on pages.
The optional `aliases` mapping names synonyms that validation rejects.

```markdown
---
type: Dictionary
aliases:
  tests: testing
---
# Tags

- testing: Test strategy and techniques
- python: Python language and tooling
```

The script reads inline and block tag lists. Each category directory owns a
generated `index.md`. Entries use the page title, first level-one heading or
filename, in that order, and include the page type. Local inline Markdown
links become relative to their page. A leading slash refers to the base root.

Without `--no-push`, a clean validation in a Git base with a remote publishes
Markdown changes to `origin` (or the first available remote). A failed push
exits with code 2. Run the same command again to retry the push.
