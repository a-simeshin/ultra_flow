# Discipline profiles

A discipline profile says what counts as the product, how to verify it and
which module modes to use. It is a `profile.toml` plus optional OKF pages in
`profiles/<name>/`, looked up in this order: the project
(`.ultra_flow/profiles/`), installed packs, then uf itself. The first match
wins.

| Field | Type | Meaning |
| --- | --- | --- |
| `name` | string | Must equal the directory name when present. |
| `extends` | string | Profile to start from. Tables merge by key, so overriding one check keeps the others; other values replace. |
| `indicators` | table of `globs`, `dependencies` | Files and dependency names that detect this kind of project. |
| `product` | kind or list of globs | A kind (`software`, `docs`, `architecture`) or the globs B1 counts; other files are not product. |
| `exclude` | list of globs | Files B1 never counts. |
| `checks` | table of `fast`, `full` | Default commands, a string or an argv list. |
| `triggers` | list of strings | Signals that make a change class L. |
| `deny_commands` | list of strings | Shell commands that change a real environment (`terraform apply`, `kubectl delete`, `dbt * --target prod`): the agent prepares them and the human runs them. See below. |
| `scope` | principle id to globs | Where a principle applies. |

Every other table is configuration, for example `[modules.<id>] mode = "warn"`.
It forms the `profile` layer between the package defaults and the user layer,
and `uf config list` shows each value with source `profile:<name>`, naming the
profile along `extends` that set it.

Select the project profile with `profile = "<name>"` in
`.ultra_flow/config.toml`, and per path with
`[[paths]] path = "web" profiles = ["frontend"]`; the most specific path wins.

```bash
uf profile list               # names and where each is defined
uf profile show <name>        # merged values with their sources (--json)
uf profile for web/src/a.ts   # profiles that apply to a file
```

`uf profile show` without a name prints the setup interview answers instead.

## Commands the human runs

`deny_commands` of every enabled profile (`profile` and the `[[paths]]` entries) apply to the runtime's shell tool
(`Bash` on Claude Code, `run_shell_command` on GigaCode). A pattern is tokenised like a shell line: the first token is the
program (any directory), the other tokens must follow in order with anything between them, `*` matches one token and
`--key=value` counts as `--key value`. A compound command is checked per part (`&&`, `||`, `;`, `|`). A match is denied
with the command shown and "Prepare the command; the human runs it." The decision comes from the hook-state snapshot.

This is best effort: a script, an alias or `sh -c "..."` runs past it, and writes through the shell stay outside the
guarantees. The shell hook is part of every installed adapter (a plugin matcher cannot depend on the project) and does
not fail closed; in a project without `deny_commands` it exits on the snapshot.
