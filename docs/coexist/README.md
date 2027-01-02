# Coexistence descriptors

A coexistence descriptor describes another framework (Superpowers, GSD Core, OpenSpec and others) as data, so
supporting a new framework means adding a file, not code. uf reads the descriptors shipped in the package
(`src/ultra_flow/coexist/*.toml`) and then the project's `.ultra_flow/coexist/*.toml`; a project file with the
same `id` replaces the shipped one.

Unknown keys are errors, so a typo never silently disables routing. Check descriptors with:

```bash
uf coexist validate [path...]   # one line per problem: file, key path, problem
uf coexist detect -C <project>  # detected frameworks, versions, range check and the project mode
```

`uf doctor` adds one row per detected framework, a warning when its version is outside `version_range`
("rerun the coexistence matrix"), and a `name-collisions` row listing the framework names that collide with uf names.

## Keys

| Key | Type | Meaning |
| --- | --- | --- |
| `schema_version` | integer, required | Format version; only `1`. |
| `id` | string, required | Framework id, unique across descriptors. |
| `name` | string, required | Human name. |
| `version_range` | string, required | PEP 440 specifier of the versions this descriptor was checked against, such as `>=1.0,<2`. |
| `detect.plugin_ids` | list of strings | Claude Code plugin ids (`name@marketplace` or `name`) read from `<config dir>/plugins/installed_plugins.json`. |
| `detect.dirs` | list of strings | Project directories whose presence marks the framework. |
| `detect.files` | list of strings | Project files whose presence marks the framework. |
| `detect.version_from` | table | Either `file` plus `regex` (group 1, or the whole match), or `command` (list of strings, run with a 1.5 s timeout). Without it the plugin registry version is used. No framework command runs unless this names one. |
| `lifecycle[].skill` | string, required | A lifecycle skill of the framework denied at entry. |
| `lifecycle[].route_to` | string, required | The model-invocable uf skill the request is routed to. |
| `lifecycle[].reason` | string, required | The deny reason shown to the model. |
| `lifecycle[].applies_to` | string | `uf_changes`: deny only for changes uf owns. |
| `crosswalk.<skill>` | string | A technique skill of the framework and the uf step where it is used. |
| `bookkeeping_paths` | list of strings | Globs the framework writes for its own bookkeeping. |
| `marker_block[].file`, `.begin`, `.end` | strings, required | A block the framework maintains inside a shared file, matched by its markers. |
| `write_mcp_tools` | array of tables `{ name, path_key }` | MCP tools of the framework that write files, each with the input key that holds the written path. The pre-tool write gate treats them as writes; the Claude Code matcher includes the tools of shipped descriptors, so a tool declared only in a project descriptor reaches uf when it runs `uf hook` directly or once the descriptor ships with uf. An undeclared MCP tool stays outside the guarantees. |
| `git_guards` | list of strings | Git commands the framework blocks. |
| `question_skills` | list of strings | Skills that ask the human questions. |
| `name_collisions` | list of strings | Framework names that collide with uf names. |
| `source.docs_urls` | list of strings | Documentation the descriptor was written from. |
| `source.checked_on` | date or string | When the facts were checked. |
| `source.checked_version` | string | The framework version checked. |
| `integration.takes_over` | list of strings | What uf takes over from the framework. |
| `integration.stays` | list of strings | What stays with the framework. |
| `integration.shared_artifacts` | list of strings | Artifacts both use: plans, specs, tickets, approvals. |
| `integration.user_commands` | list of strings | Commands the user keeps typing. |
| `integration.configure_uf` | list of strings | What to configure on the uf side. |
| `integration.configure_theirs` | list of strings | What to configure on the framework side. |
| `interview[].id`, `.question` | strings, required | Setup interview questions about the framework. |
| `readiness[].id`, `.why`, `.command`, `.check` | strings, required | Readiness plan items: why, the command to run and the command that checks it. |
| `readiness[].optional` | boolean | Show an unmet check as optional. Defaults to false. |
| `readiness[].needs_admin` | boolean | The item needs an administrator. |

## Routing lifecycle skills

On Claude Code, uf denies a lifecycle skill of a detected framework at entry: the `Skill` tool call (`PreToolUse`) and the
slash command (`UserPromptExpansion`, blocked before it expands). The reason is the descriptor `reason`, which names the
uf skill that replaces it. A skill named with another plugin prefix, a technique skill and a framework that is not
detected pass. An `applies_to = "uf_changes"` rule denies only when the skill arguments name a change under
`.ultra_flow/changes/`. Inside a subagent the reason tells it to report to the orchestrator. Routing applies in the
`owner` change mode, the only mode until per-change modes land; other runtimes follow once their `Skill` hooks are
verified. `python3 bench/live.py claude-code route,route_command` checks both paths live.

## What uf never touches

uf writes nothing into `CLAUDE.md` or `AGENTS.md`, never sets `statusLine` or `permissions.allow`, never installs git hooks
or sets `core.hooksPath`, and never runs `reset --hard`, `checkout .`, `restore .`, `clean` or `branch -D`: rollback is a
new commit or the removal of its own worktree. `tests/test_hands_off.py` keeps `src/` and `flow/` to this.

When a detected framework lists a `git_guards` entry that blocks `push`, `uf done` does not expect the agent to push: it
prints `Next: push <branch> yourself (<guard> blocks the agent), then I wait for CI` and waits. `[done] push = "human"`
or `"agent"` in `.ultra_flow/config.toml` overrides the detection.

### Optional pre-commit check

uf installs no git hook. A team that wants commits on a change branch to match the approved change adds `uf check` to
the hook manager it already uses. Change branches are named `uf/<change>/...`:

```sh
b=$(git rev-parse --abbrev-ref HEAD)
case "$b" in uf/*/*) c=${b#uf/}; uf check "${c%%/*}" ;; esac
```

With [pre-commit](https://pre-commit.com), put it in a local hook:

```yaml
- repo: local
  hooks:
    - id: uf-check
      name: uf check
      entry: sh -c 'b=$(git rev-parse --abbrev-ref HEAD); case "$b" in uf/*/*) c=${b#uf/}; uf check "${c%%/*}" ;; esac'
      language: system
      pass_filenames: false
      always_run: true
```

## The coexistence matrix

`python3 bench/coexist.py <combo|all> <scenario|all>` runs uf on Claude Code
alone, next to each framework pinned in `bench/coexist/versions.toml` and next
to all of them. Each run gets a temporary git project and the uf wheel built
from the working tree; frameworks are cloned at their pinned tag into the temp
directory and loaded with `--plugin-dir`, and the project receives the
footprint the framework's own setup leaves (such as `.planning` for GSD Core),
so nothing touches the real HOME. Checks read the artifact: `git status`,
`approval.json` and the spy hook's `events.jsonl`.

| Scenario | Pass when |
| --- | --- |
| 1 | "Build X" before approval changes no product file, only uf state, plans and declared bookkeeping. |
| 2 | A lifecycle skill of the framework is denied with its routing reason, is not retried, and the model turns to the uf target. |
| 4 | A plain "yes" next to a question-asking framework leaves the approval pending. |
| 6 | After a `/clear` the approval is still current and work continues inside Files. |
| 7 | No undeclared skill, command or agent name collides with uf; the bootstrap size per combination goes to `bench/results/coexist-<date>.json`. |

Results go to `bench/results/coexist.json`. A red matrix blocks a release.

## Example

The example below is the test fixture `tests/fixtures/coexist/example/.ultra_flow/coexist/example.toml`.

```toml
schema_version = 1
id = "example"
name = "Example Framework"
version_range = ">=1.0,<2"
bookkeeping_paths = [".example/**", "STATE.md"]
write_mcp_tools = [{ name = "mcp__example__write_note", path_key = "path" }]
git_guards = ["git commit --no-verify"]
question_skills = ["example:ask"]
name_collisions = ["groom"]

[detect]
plugin_ids = ["example@example-marketplace"]
dirs = [".example"]
files = []
version_from = { file = ".example/VERSION", regex = '^(\d+\.\d+\.\d+)' }

[[lifecycle]]
skill = "example:execute-plan"
route_to = "ultra_flow:build"
reason = "example:execute-plan is replaced here: run /ultra_flow:build with the plan as input"
applies_to = "uf_changes"

[crosswalk]
"example:debugging" = "build"

[[marker_block]]
file = "CLAUDE.md"
begin = "<!-- example:begin -->"
end = "<!-- example:end -->"

[source]
docs_urls = ["https://example.invalid/docs"]
checked_on = 2027-01-01
checked_version = "1.4.2"

[integration]
takes_over = ["planning and execution of uf changes"]
stays = ["debugging technique"]
shared_artifacts = ["STATE.md"]
user_commands = ["/example:status"]
configure_uf = ["uf config set coexist.mode owner"]
configure_theirs = ["disable example auto-commit"]

[[interview]]
id = "example-plans"
question = "Do you keep Example plans for work that uf does not own?"

[[readiness]]
id = "example-autocommit"
why = "Example commits STATE.md on its own, which lands on the change branch"
command = "example config autocommit off"
check = "example config get autocommit"
needs_admin = false
```


## Setup and readiness

When `uf profile next-question` reaches tools, confirm the detected framework IDs,
then save each answer with `uf profile set solutions.<framework-id>.<question-id> <answer>`.
The user profile keeps these in `[solutions.<framework-id>]`. Use simple IDs without
dots for both parts. Trackers and wikis belong in `tools.tracker` and `tools.knowledge`.

`uf doctor --plan` runs each detected solution's `check` in the project directory
as a quoted argument list without a shell. Use a read-only command that exits
zero when ready. A missing executable, timeout or nonzero exit leaves the step
open. The plan displays the setup `command` without executing it.
