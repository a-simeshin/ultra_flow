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
```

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

`paths` are the repository-relative POSIX paths the action touches.

Output on stdout:

```json
{"verdict": "pass", "reason": "", "findings": [{"path": "src/x.py", "line": 3, "message": "..."}], "context": ""}
```

`verdict` is `pass` or `fail`; the other keys are optional. A crash, a
timeout, a missing executable, or output that is not such an object is a
module failure: with `fail = "closed"` it becomes a failing verdict with the
error, with `fail = "open"` it passes and the error is written to the report.

Built-in modules implement the same dicts in Python. `uf module run <id>`
serves them over stdin and stdout; the hook may call the function directly
with the identical request.
