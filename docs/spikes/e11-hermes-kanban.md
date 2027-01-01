# E11-02 spike: the Hermes kanban

Checked on 2027-01-01 on macOS with Hermes Agent v1.0.6+235.g9cbc59e (2026.9.24), against the docs at
`nousresearch/hermes-agent` (`apps/docs/content/en/user-guide/features/kanban.md` and `kanban-tutorial.md`).
Every command ran with `HERMES_HOME=/tmp/hermes-spike`, a throwaway home: `hermes kanban init` created
`/tmp/hermes-spike/kanban.db`, and the real `~/.hermes/kanban/` was unchanged.

The facts the later E11 issues rely on are recorded in `src/ultra_flow/runtimes/hermes.toml` (`[kanban]`).

## Summary

| Need | Call | Observed |
| --- | --- | --- |
| Create | `hermes kanban create "<title>" --assignee <profile> [--parent <id>]... --json` | JSON with `id` (`t_2a6435d9`) and `status`: `ready` without parents, `todo` with an open parent |
| Depend | `--parent <id>` at create, or `hermes kanban link <parent> <child>` | child waits in `todo` (`dependency_wait`) and is `promoted` to `ready` when the parent completes |
| Statuses | columns | `triage`, `todo`, `ready`, `running`, `review`, `blocked`, `done`, `archived` |
| Approve | `request-review` by the worker, then `complete` by the owner | `review_requested`, then `completed`; reject with `reopen-review` (`review_reopened`, back to `ready`) |
| Ask the owner | `block <id> "<reason>" --kind needs_input`, answered with `unblock` | `blocked` with `kind: needs_input`, then `unblocked` |
| Outcomes | `hermes kanban watch` (all kinds) | one line per `task_events` row, success included |
| Reconnect | `watch` again, then `show <id> --json` | a restarted `watch` starts at the tail: events during the gap are only in `show --json` (or the dashboard WebSocket `/events?since=<event_id>`) |

`triage` is not an approval column: a task leaves it only through the LLM specifier or decomposer
(`hermes kanban specify` / `decompose`), and `promote` refuses it
(`promote only applies to 'todo' or 'blocked'`). Owner approval of a result is the review step.

Tasks stay in `ready` until a dispatcher runs (`hermes gateway start` hosts it, ticking every 60 s); in the
spike the worker side was played by hand with `claim`.

## Create two cards with a dependency

```console
$ hermes kanban create "Parent card" --assignee default --json
{"id": "t_2a6435d9", "status": "ready", "assignee": "default", ...}
$ hermes kanban create "Child card" --assignee default --parent t_2a6435d9 --json
{"id": "t_768dc1d3", "status": "todo", ...}
$ hermes kanban list
▶ t_2a6435d9  ready     default               Parent card
◻ t_768dc1d3  todo      default               Child card
```

A dependency can also be added later:

```console
$ hermes kanban link t_2897ff65 t_af752cd0
Linked t_2897ff65 -> t_af752cd0
Note: t_af752cd0 was ready and is now todo ...
```

## Move the parent through review to done

```console
$ hermes kanban claim t_2a6435d9
Claimed t_2a6435d9
Workspace: /tmp/hermes-spike/kanban/workspaces/t_2a6435d9
$ hermes kanban request-review t_2a6435d9 --summary "implemented, tests green"
Requested review for t_2a6435d9: implemented, tests green
$ hermes kanban list
◎ t_2a6435d9  review    default               Parent card
$ hermes kanban complete t_2a6435d9 --result "approved by owner"
Completed t_2a6435d9
$ hermes kanban list
✓ t_2a6435d9  done      default               Parent card
▶ t_768dc1d3  ready     default               Child card
```

`request-changes` applies only to an active review run dispatched to a reviewer profile
(`cannot request changes for t_2a6435d9: task is not in an active review run`); the owner's rejection from the
CLI is `reopen-review`.

## The observer

`hermes kanban watch --interval 0.5` (no `--kinds`, so success is not filtered out) printed, for the run above:

```text
[2027-01-01 01:22] t_2a6435d9 created            (@default) {'assignee': 'default', 'status': 'ready', 'parents': [], ...}
[2027-01-01 01:22] t_768dc1d3 created            (@default) {'assignee': 'default', 'status': 'todo', 'parents': ['t_2a6435d9'], ...}
[2027-01-01 01:22] t_768dc1d3 dependency_wait    (@default) {'reason': 'parent_not_done', 'parent': 't_2a6435d9'}
[2027-01-01 01:22] t_2a6435d9 claimed            (@default) {'lock': '...:55435', 'expires': 1798763879, 'run_id': 1}
[2027-01-01 01:23] t_2a6435d9 review_requested   (@default) {'summary': 'implemented, tests green', 'implementer': 'default', 'reviewer': None}
[2027-01-01 01:23] t_2a6435d9 completed          (@default) {'result_len': 17, 'summary': 'approved by owner'}
[2027-01-01 01:23] t_768dc1d3 promoted           (@default)
```

### Disconnect and reconnect

The watcher was stopped, the child was claimed and blocked, then the watcher was started again:

```console
$ hermes kanban claim t_768dc1d3
$ hermes kanban block t_768dc1d3 "needs owner input" --kind needs_input
Blocked t_768dc1d3: needs owner input
$ hermes kanban unblock t_768dc1d3           # watcher running again from here
$ hermes kanban claim t_768dc1d3
$ hermes kanban request-review t_768dc1d3 --summary "child done"
$ hermes kanban reopen-review t_768dc1d3
Reopened t_768dc1d3
```

The restarted watcher printed `unblocked`, `claimed`, `review_requested`, `review_reopened`, but not the
`blocked` event from the gap. `hermes kanban show t_768dc1d3 --json` (keys `task`, `latest_summary`, `parents`,
`children`, `comments`, `events`, `runs`) holds every event with `kind`, `payload`, `created_at` and `run_id`,
including the missed one:

```text
{'kind': 'blocked', 'payload': {'reason': 'needs owner input', 'kind': 'needs_input', 'recurrences': 1, 'source_status': 'ready'}, 'created_at': 1798763006, ...}
```

So the adapter's observer must, on every (re)start, replay `show --json` events newer than the last
`created_at` it handled for each open card, then follow `watch`.

## Outcome events

Observed in the spike: `created`, `dependency_wait`, `promoted`, `claimed`, `commented`, `review_requested`,
`review_reopened`, `blocked`, `unblocked`, `completed`.

From the docs' event reference (they need a dispatcher and a real worker, so the spike did not produce them):
`crashed`, `timed_out`, `gave_up`, `reclaimed`, `spawn_failed`, `protocol_violation`, `stale`, `spawned`,
`heartbeat`. The names in the E11 epic (`changes_requested`) do not exist as event kinds in this version: the
CLI rejection is `review_reopened`.

## Side effect to know about

Any `hermes` call without `HERMES_HOME` acts on the real home: the first `hermes --help` in this spike started
Hermes's own background plugin maintenance in `~/.hermes` (`.hermes-update-in-progress`). Tests and benches
must always export a throwaway `HERMES_HOME` before the first call.
