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
