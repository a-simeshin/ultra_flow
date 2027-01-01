# Modules

Every uf capability is a module. Built-in modules ship in the package and use
the same interface as custom ones; there are no bypasses.

## Discovery

uf reads `module.toml` files from, in order:

1. the package: `ultra_flow/modules/<id>/module.toml`;
2. installed packs;
3. the project: `.ultra_flow/modules/<id>/module.toml`.

Two modules with the same `id` are an error that names both paths: a project
module cannot silently replace a built-in one.

## Prompt slots

A flow prompt can include `{{SLOT:analyst.research}}`. The renderer tells the
agent to run `uf slot show analyst.research` and follow its output. The command
prints each available file under a source heading, starting with the package
default in `ultra_flow/slots/analyst.research.md`, then `slots/analyst.research.md`
beside the user config file, then `.ultra_flow/slots/analyst.research.md` in
the project. Missing files contribute nothing.

Run `uf slot list` to see which layers define each slot. Files with no matching
placeholder in `flow/` appear as `unknown`.

## Packs

Run `uf pack add ./acme-rules`, `uf pack add git+https://example.org/acme-rules.git@v1.0`
or `uf pack add acme-rules==1.0`. PyPI installs require a wheel and pip.
Put manifests under `modules/<id>/module.toml`. A local or Git pack can set
`name` and `version` in a top-level `pack.toml`. Otherwise uf uses the
directory or repository name and the local tree hash or Git ref.

Commit `.ultra_flow/uf.lock` with the project. Each entry pins the name,
source, version, SHA-256 and third-party status. uf checks the cached tree
under `$XDG_CACHE_HOME/ultra_flow/packs/<name>/<version>` (default cache
root `~/.cache`) before loading modules and reports both hashes on mismatch.
`uf pack list` shows installed packs. `uf pack remove <name>` removes the
project pin and leaves the shared cache intact.

`uf config list` marks third-party modules. Only `uf-*` packs from PyPI or
`github.com/a-simeshin/ultra_flow` qualify as official. Adding a pack runs
none of its code. Pack commands stay off until `uf trust` is available.

## Manifest

```toml
id = "scope"                      # required, unique
description = "Writes stay inside Files of the approved change"  # required
events = ["pre_tool"]             # required: session_start, prompt, pre_tool, post_tool,
                                  # stop, cwd_changed, prompt_expansion, task_end, change_end
command = ["uf", "module", "run", "scope"]  # required argv; any language
scope = ["**"]                    # path globs the module applies to
fail = "closed"                   # what a crash or timeout means: closed (fail) or open (pass, reported)
default_mode = "block"            # block, warn or off
core = false
fixtures = ["fixtures/fail", "fixtures/pass"]  # a failing and a passing example

[params]                          # parameters with defaults
timeout = 10

[params.max_files]                # a parameter that declares which way relaxes it
default = 20
relax = "up"                      # raising it relaxes; "down": lowering it relaxes
```

## Changing settings

`uf config set [--user] <key> <value>` validates the value and writes the
project layer (`.ultra_flow/config.toml`) or, with `--user`, the user layer.
A tightening applies at once: a mode raised (`off`, `warn`, `block`), a
limit moved against its `relax` direction, an item removed from a list that
relaxes as it grows. Anything else is a relaxation, including every key
whose direction is not declared. A relaxation is recorded in
`.ultra_flow/runs/config-pending.json` and applies only after the human
types `approve config <nonce>` in chat; `uf config apply <nonce>` run by the
agent is refused until the hook has recorded that phrase. With the core
`approval` module off, relaxations apply at once and `uf config list` shows
them on the `Weakened guarantees` line. Every project-layer change moves
`config_hash`, so approvals made before it go stale.

## Modes

- `block`: a failing verdict stops the work.
- `warn`: a failing verdict is written to `.ultra_flow/runs/report-<change>.jsonl`
  and work continues.
- `off`: the module does not run at all.

List modules with `uf modules [--json]`.

## Protocol

A module is any executable. uf starts its `command` with the project root as
the working directory, `PYTHONUTF8=1`, and a timeout (`params.timeout`, default
10 seconds). `{dir}` in an argument is replaced with the module's directory,
so a script next to `module.toml` is `["python3", "{dir}/check.py"]` or, with
dependencies in a `# /// script` header, `["uv", "run", "--script", "{dir}/check.py"]`.

Input on stdin:

```json
{"schema_version": 1, "module": "scope", "event": {"kind": "pre_tool", "tool": "write", "...": "..."},
 "project": "/path/to/repo", "change": "add-export-k3f9", "contract": {"...": "..."},
 "params": {"timeout": 10}, "mode": "block", "paths": ["src/export.py"]}
```

`paths` are the repository-relative POSIX paths the action touches. A
`pre_tool` request also carries `changes`: every open change with `name`,
`approved` (approved and unchanged since), `reason` (why not) and `files`.

Output on stdout:

```json
{"verdict": "pass", "reason": "", "findings": [{"path": "src/x.py", "line": 3, "message": "..."}], "context": ""}
```

`verdict` is `pass` or `fail`; the other keys are optional. `next` names the
step for the main agent; for a subagent uf replaces it with "stop and report
this to the orchestrator". A crash, a
timeout, a missing executable, or output that is not such an object is a
module failure: with `fail = "closed"` it becomes a failing verdict with the
error, with `fail = "open"` it passes and the error is written to the report.

## Writing a module

`uf new module <id>` writes `.ultra_flow/modules/<id>/` with `module.toml`
(default mode `warn`), `check.py` (run with `uv run --script`) and two examples:
`fixtures/fail/` and `fixtures/pass/`, each a `request.json` merged over the
default request plus `files/` copied into a temporary project root.
`uf module test <id>` passes only when the fail example fails and the pass
example passes; the result is cached in `.ultra_flow/runs/module-tests.json`
under the hash of the module directory. A project or pack module set to
`block` runs as `warn` until its current version has passed, and
`uf config list` says so. `uf new profile <name>` writes `profile.toml`
(`indicators`, `product`, `checks`, `[modules]`), `knowledge/` and the same
fixtures. Built-in modules ship fixtures too and pass them in CI.

## Built-in write gates

All three run on `pre_tool` for file-tool writes, fail closed and block by
default; the first blocking verdict denies the write.

- `protected-state`: `approval.json`, `journal.jsonl`, `.ultra_flow/config.toml`
  and any other `.ultra_flow/**` path outside an approved change's Files are
  written only through `uf` commands. It always blocks: a config that sets it
  to `warn` or `off` is an error.
- `approval`: with no approved, current open change, writes are denied, except
  plan files under `openspec/changes/` (editing them voids approval through
  the plan hash).
- `scope`: a write must be in Files of an approved, current open change.

## Built-in visual check

`visual` runs when approval is requested and at `change_end`, and blocks by
default: `openspec/changes/<name>/visual.html` must pass the diagram-design
checkers with zero findings, and its bytes are part of the approval hash. See
[Diagram Design](coexist/diagram-design.md).

Built-in modules implement the same dicts in Python. `uf module run <id>`
serves them over stdin and stdout; the hook may call the function directly
with the identical request.
