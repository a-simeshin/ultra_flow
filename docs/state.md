# State

Everything uf knows about a project lives in `.ultra_flow/` at the repository
root. Every worktree of the repository reads the same directory (resolved
through `git rev-parse --git-common-dir`). Files are written atomically (temp
file and rename), in UTF-8 with LF line endings, and carry `schema_version`;
uf reads the current and the previous major version.

| Path | Contents | In git |
|---|---|---|
| `.ultra_flow/principles.toml` | Selected principles and parameters. The agent cannot edit this file, and approval includes its hash | Yes |
| `.ultra_flow/changes/<name>/contract.json` | Change contract v1: name, mode, class, limits, tasks (`id`, `title`, `files`, `tests`, `depends`, optional `estimate_lines`), scenarios, `plan_hash`, `base_sha`, `issue`, `source` | Yes |
| `.ultra_flow/changes/<name>/approval.json` | Approval hash, approver, authorizing message, and whether approval was manual or automatic | Yes |
| `.ultra_flow/changes/<name>/journal.jsonl` | Append-only events `{at, event, ...}` written by uf commands; the change state derives from it | Yes |
| `.ultra_flow/quarantine.toml` | Quarantined flaky tests, changed only through a change | Yes |
| `.ultra_flow/runs/` | Run logs, gate output. The only gitignored part | No |
| `<runtime directory>/ultra_flow-manifest.json` | SHA of each installed file | No |

Change names are unique without coordination: `uf change name <slug>` adds
four random base32 characters (`add-export-k3f9`). Check a contract with
`uf contract check <name>`; print it with `uf contract show <name> [--json]`.

## Change state

`uf status [<change>] [--json]` shows every open change with its state and
last journal event. The state is never stored; it is read from the journal:
`contract` and `stale` mean grooming, `approved` approved, `task_start` and
`task_result` building (task N of M, from the contract), `verify` verifying,
then `done`, `parked` (`resumed` returns to the state before), `cancelled`.
`uf task <change> <task> start|pass|fail [--message]` records task events.
Each event is one `O_APPEND` write, so parallel processes never split a line.

## Migrating v1 task estimates

Existing contracts remain valid. Missing estimates contribute zero to the B1 planning total.
For manual contracts, add a non-negative integer `estimate_lines` to each task.
For OpenSpec changes, add an indented `- EstimateLines: 40` alongside Files and Tests
and regenerate the contract with `uf contract <change>`. The build check always counts the actual diff.
