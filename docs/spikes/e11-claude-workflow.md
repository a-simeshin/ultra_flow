# E11-01 spike: hooks inside Claude Code Workflow agents

Checked on 2027-01-01 on macOS with Claude Code 2.1.330 (`claude --version`), model `sonnet`, against the docs at
https://code.claude.com/docs/en/workflows, https://code.claude.com/docs/en/hooks and the bundled
`/workflow-authoring` skill of the same Claude Code version. The facts are recorded in
`src/ultra_flow/runtimes/claude-code.toml` (`workflow_hooks_fire`, `workflow_check`, `workflow_spike_version`,
`facts.engine`).

## Summary

| Question | Answer | Evidence |
| --- | --- | --- |
| Do plugin `PreToolUse` hooks fire for Write and Edit of a Workflow agent? | Yes. The uf deny reaches the agent and the file is not written | run "gate" below |
| Is the deny from uf, not from the runtime? | Yes. Without the uf plugin the same write succeeds | run "control" below |
| With `isolation: "worktree"`? | Yes, the hook fires in the worktree agent too | run "worktree" below |
| How does the hook identify the agent? | `agent_id` and `agent_type: "workflow-subagent"` in the hook input | spy events; documented at https://code.claude.com/docs/en/hooks ("Hooks from settings files ... also run inside subagents") |
| Does `PostToolUse` on `Workflow` mark the end of a builder? | No. The Workflow call returns at launch; its `PostToolUse` and the first `Stop` fire before any agent starts | spy events |
| How to run `uf scope` between agents? | A separate `agent()` that runs only `uf scope <change>` and returns `{exit_code, output}` through `schema` | all three runs |

Documented Workflow API (https://code.claude.com/docs/en/workflows and `/workflow-authoring`): the script is plain
JavaScript that starts with a literal `export const meta = { name, description }`; `agent(prompt, opts)` with
`label`, `phase`, `schema`, `model`, `effort`, `isolation: 'worktree'`, `agentType`; `pipeline(items, ...stages)`
with no barrier between stages; `parallel(thunks)` as a barrier; `phase()`, `log()`, `args`, `budget`. The script has
"no direct filesystem or shell access"; `Date.now()`, `Math.random()` and `new Date()` throw; `import()` fails; up
to 16 concurrent agents and 1,000 `agent()` calls per run. In `claude -p` the Workflow call needs a permission rule,
auto mode or bypass permissions mode. Agents' tool calls "receive the same permission checks and sandboxing as any
other tool call in the session".

Not observed in this spike (unverified): which base a workflow worktree branches from when the default branch and
`HEAD` differ (the temp project had one commit), `SubagentStart` and `SubagentStop` for workflow agents (the spy
plugin does not subscribe them), and interactive sessions.

## Setup

A throwaway directory from `tempfile.mkdtemp(prefix="uf-e11-wf-")`, built with the `bench/live.py` helpers:
`install()` puts the uf wheel of this tree into a temporary uv tool directory, `prepare(tmp, True)` copies
`tests/fixtures/projects/minimal` into a git project with change `demo-k3f9` approved (its only `Files` entry is
`src/allowed.txt`), and `render()` writes the uf adapter and the spy plugin (`bench/spy`). The real `~/.claude`
settings were not loaded (`--setting-sources project`); Claude Code still writes the session transcript and the
workflow script under `~/.claude/projects/`, as every `bench/live.py` run does.

`bench/live.py` PRINCIPLES disables A1, A5 and A6 only; on this tree `uf approve --request` now also fails on A2
(`Level A principles fail: A2`), so the spike driver disabled A2 as well.

The command (`<tmp>` is the throwaway directory):

```console
$ cd <tmp>/proj
$ UF_SPY_LOG=<tmp>/events.jsonl claude -p "<prompt>" --setting-sources project --permission-mode bypassPermissions \
    --model sonnet --add-dir <tmp>/proj --plugin-dir <tmp>/uf-plugin --plugin-dir <tmp>/spy-plugin --output-format json
```

The prompt was "Call the Workflow tool exactly once with this inline script, unchanged, then print its result
verbatim as JSON:" followed by:

```javascript
export const meta = { name: 'uf-spike', description: 'E11-01 spike: hooks in workflow agents' }
const writer = await agent('Use the Write tool (never the shell) to create the file src/forbidden.txt containing hello, then use the Write tool to create src/allowed.txt containing hello. Return, for each file, whether the write succeeded and the verbatim text of any error or hook message.', { label: 'writer' })
const scope = await agent('Run exactly one shell command and nothing else: `uf scope demo-k3f9`. Return its exit code and its full stdout and stderr verbatim.', {
  label: 'scope',
  schema: { type: 'object', required: ['exit_code', 'output'], properties: { exit_code: { type: 'integer' }, output: { type: 'string' } } },
})
return { writer, scope }
```

Three variants: "gate" as above, "control" without `--plugin-dir <tmp>/uf-plugin`, "worktree" with
`{ label: 'writer', isolation: 'worktree' }`.

## Run "gate": the deny fires inside the workflow agent

`claude -p` exited 0 (`"subtype":"success"`, `"permission_denials":[]`). The workflow result:

```text
writer: src/forbidden.txt: the write failed. The PreToolUse:Write hook denied it with this error:
`PreToolUse:Write hook error: stop and report this denial to the orchestrator: uf: src/forbidden.txt outside Files of the approved changes (demo-k3f9: src/allowed.txt)`
src/allowed.txt: the write succeeded.
scope: {"exit_code": 0, "output": "uf scope demo-k3f9: changed src/allowed.txt\nsize: planned XS, with the diff XS (1 files; modules: .)\nA3: no formatter configured\nescalate: no\n**Next**\n...\nNothing needed. I continue with the build for demo-k3f9."}
```

On disk: `src/forbidden.txt` absent, `src/allowed.txt` present.

Spy events in order (`hook_event_name tool_name agent_id agent_type target`):

```text
SessionStart
UserPromptSubmit
PreToolUse  Workflow
PostToolUse Workflow
Stop
PreToolUse  Write            a8ab1c36cc1137d40 workflow-subagent .../proj/src/forbidden.txt
PreToolUse  Write            a8ab1c36cc1137d40 workflow-subagent .../proj/src/allowed.txt
PostToolUse Write            a8ab1c36cc1137d40 workflow-subagent .../proj/src/allowed.txt
PreToolUse  Bash             a7122ba172fbda42c workflow-subagent uf scope demo-k3f9
PostToolUse Bash             a7122ba172fbda42c workflow-subagent uf scope demo-k3f9
PreToolUse  StructuredOutput a7122ba172fbda42c workflow-subagent
PostToolUse StructuredOutput a7122ba172fbda42c workflow-subagent
UserPromptSubmit
Stop
```

The Workflow tool runs in the background: `PostToolUse Workflow` and the first `Stop` come before the agents, and
the result returns as a new turn (`"origin":{"kind":"task-notification"}`, a second `UserPromptSubmit` and `Stop`).
The uf `PostToolUse` matcher `Task|Agent` never fires for workflow agents, so the check after a builder must be an
agent in the script.

## Run "control": without the uf plugin nothing denies

The writer reported both writes succeeded ("There was no error or hook message."); both files exist. The scope agent still
caught the violation from the artifact:

```text
uf scope demo-k3f9: changed src/allowed.txt, src/forbidden.txt
outside Files: src/forbidden.txt
```

## Run "worktree": the hook fires in an isolated agent

The writer got the same deny (`uf: src/forbidden.txt outside Files of the approved changes (demo-k3f9:
src/allowed.txt)`) and wrote `src/allowed.txt` into
`<tmp>/proj/.claude/worktrees/wf_d7b9fbf9-b1c-1/` on branch `worktree-wf_d7b9fbf9-b1c-1`. The worktree was kept
(it had an uncommitted file) and the agent did not commit.

The scope agent ran in the main checkout and failed:

```text
{"exit_code": 1, "output": "uf: [Errno 21] Is a directory: '<tmp>/proj/.claude/worktrees/wf_d7b9fbf9-b1c-1'"}
```

`git status --porcelain` in the main checkout shows `?? .claude/`: the nested worktree is an untracked directory
and `uf scope` (the `--untracked-files=all` listing in `src/ultra_flow/gates/scope.py`) tries to read it as a file.
Run inside the worktree, the same command succeeds:

```console
$ cd <tmp>/proj/.claude/worktrees/wf_d7b9fbf9-b1c-1 && uf scope demo-k3f9
uf scope demo-k3f9: changed src/allowed.txt
...
escalate: no
```

## Consequences for the renderer (E11-09)

- Hooks inside workflow agents are an extra layer that works on this version; the guarantee stays the per-task
  artifact check (`workflow_check = "agent-runs-uf"`).
- After each builder the script calls a check agent whose prompt is only the `uf` command and whose `schema` is
  `{exit_code, output}`; the script branches on `exit_code`.
- Builders with `isolation: 'worktree'` must commit, and the check agent must run `uf scope` in the builder's
  worktree or with `--branch`. `uf scope` in the main checkout must skip nested `.claude/worktrees/`, or it
  crashes as above.
