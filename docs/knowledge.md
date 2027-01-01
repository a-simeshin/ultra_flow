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

## Splitting project notes into pages

`python plugins/okf-wiki/tools/split_notes.py BASE --dry-run` prints, for every
`knowledge/<project>-notes.md` that still has `## ` sections, the section count,
a SHA-256 of the normalised section text and the pages it would create. It
writes nothing. Without `--dry-run` each section becomes
`knowledge/<project>/<slug>.md` with the file's `type` and `tags`, the heading
as `title` and the original text; relative links are rebased to the new
location. The notes file keeps its front matter and preamble and becomes an
index of the pages, so inbound links still resolve. Afterwards the script runs
the `okf_reindex.py` validation (without publishing) and checks that the page
count and the text hash are unchanged. It exits 1 on any problem and refuses
to start if a target page already exists. Review the diff in the base and run
`okf_reindex.py` to publish. Running the migration on a real base is a manual
step for its owner.

## Corporate knowledge

Configure a read-only command or MCP server in user or project config. Only
use trusted executables and tools. Each provider stays idle until configured.
Set its module mode to `off` to disable it.

```toml
[modules.knowledge-command.params]
id = "handbook"
spaces = ["engineering"]
search = ["wiki-cli", "search"]
fetch = ["wiki-cli", "get"]
version = ["wiki-cli", "revision"]
timeout = 5

[modules.knowledge-mcp.params]
id = "intranet"
spaces = ["platform"]
command = ["wiki-mcp", "--stdio"]
search = "wiki_search"
fetch = "wiki_get"
version = "wiki_version"
timeout = 10
```

Each command reads one JSON object on stdin and prints one JSON object on
stdout. MCP tools receive the same input as their arguments and return the
object in `structuredContent` or as JSON in a text block. Every input includes
`spaces` (default `[]`). Search also receives the requested `tags` or `text`,
and fetch receives `path`. The provider returns `{"items": [...]}` for search,
`{"item": ...}` or `{"item": null}` for fetch and `{"version": "7"}` for version.
Pages need string fields `path`, `version` and `body`. Ultra Flow assigns
`command:handbook` or `mcp:intranet` from the configuration above.

Each MCP operation starts a fresh stdio session using protocol 2025-11-25.
Only configured tools advertised by the server are called. Resource links
are never followed. The timeout in seconds (default 10) covers the whole
operation. Failures produce an unavailable warning and leave local pages
available.

### Mandatory pages

A page from an internal or corporate source (Obsidian, a command or MCP
provider) marked `enforce: true` outranks every other source on its topic:
security standards and compliance rules reach the builder even when a user or
project page covers the same topic, and `uf context` reports
`obsidian (enforced) overrides user on <topic>`. Project, user, Context7 and
bundle pages cannot enforce.

A project page wins over an enforced page only through an exception the human
approved. The change lists the topic in its proposal:

```markdown
**Knowledge exceptions:** security/secrets
```

`uf contract` copies it into `knowledge_exceptions` in `contract.json`, the
approval hash covers the list, and `uf context --task <change>/<task>` applies
it. An exception added after approval voids the approval, so writes are denied
until the human approves again.
