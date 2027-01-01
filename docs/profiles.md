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
| `deny_commands` | list of strings | Commands the agent must not run. |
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
