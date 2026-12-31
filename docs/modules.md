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
