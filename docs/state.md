# State

Everything uf knows about a project lives in `.ultra_flow/` at the repository
root. Every worktree of the repository reads the same directory (resolved
through `git rev-parse --git-common-dir`). Files are written atomically (temp
file and rename), in UTF-8 with LF line endings, and carry `schema_version`;
uf reads the current and the previous major version.

| Path | Contents | In git |
|---|---|---|
| `.ultra_flow/principles.toml` | Selected principles and parameters. The agent cannot edit this file, and approval includes its hash | Yes |
| `.ultra_flow/changes/<name>/contract.json` | Change contract v1: name, mode, class, limits, tasks (`id`, `title`, `files`, `tests`, `depends`), scenarios, `plan_hash`, `base_sha`, `issue`, `source` | Yes |
| `.ultra_flow/changes/<name>/approval.json` | Approval hash, approver, authorizing message, and whether approval was manual or automatic | Yes |
| `.ultra_flow/quarantine.toml` | Quarantined flaky tests, changed only through a change | Yes |
| `.ultra_flow/runs/` | Run logs, gate output. The only gitignored part | No |
| `<runtime directory>/ultra_flow-manifest.json` | SHA of each installed file | No |

Change names are unique without coordination: `uf change name <slug>` adds
four random base32 characters (`add-export-k3f9`). Check a contract with
`uf contract check <name>`; print it with `uf contract show <name> [--json]`.
