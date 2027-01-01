# E11-01 spike: archiving two changes that modify one requirement

Checked on 2027-01-01 on macOS with OpenSpec 2.5.0 (`openspec --version`, `/opt/homebrew/bin/openspec`), in a
throwaway git repository with `HOME` pointed at a throwaway directory. The risk comes from the backlog ("Competitive
comparison", `openspec-parallel-merge-plan.md`): archiving the second of two changes that `MODIFIED` the same
requirement used to overwrite the whole requirement and drop the first change's scenarios.

## Result

The defect is fixed in 2.5.0. Archiving the second change aborts, changes no files, and the first change's scenario
survives in the live spec. `openspec validate --strict` also rejects the stale change once the first is archived.
The documented behaviour matches: `src/core/specs-apply.ts` throws "current spec contains scenario(s) not present in
the modified block ... Refresh the change spec before archiving to avoid dropping scenarios", and
https://github.com/fission-ai/openspec/blob/main/docs/troubleshooting.md says archive "refuses that change either
way, and validation now says so before you implement it".

The uf gate that rejects two unarchived changes modifying one requirement is therefore not required for OpenSpec
2.5; the `uf lint` overlap check and the `uf archive` scenario check stay to catch the conflict at planning time and
to guard older OpenSpec versions (the GitVerse runner ships 1.12).

The same scenario is automated in `tests/test_openspec_archive.py::test_spike_second_archive_keeps_the_first_changes_scenarios`
(skipped unless OpenSpec 2.5 is on `PATH`); it passed in this spike (`uv run pytest -q tests/test_openspec_archive.py`:
`2 passed`).

## Setup

The live spec `openspec/specs/auth/spec.md` has one requirement, `Login`, with one scenario, `Valid password`.
Changes `a` and `b` each carry a `## MODIFIED Requirements` delta for `Login` that keeps `Valid password` and adds
one scenario of its own (`Added by a`, `Added by b`). The files are written by `make(root, "a", "b")` from
`tests/test_openspec_archive.py`.

```console
$ export HOME=<tmp>/home
$ cd <tmp> && git init -q && openspec init --tools none --scope project --no-animation .
$ openspec validate --all --strict
✓ change/a
✓ spec/auth
✓ change/b
Totals: 3 passed, 0 failed (3 items)
```

## Archive both

```console
$ openspec archive a --yes
Task status: ✓ Complete

Specs to update:
  auth: update
Applying changes to openspec/specs/auth/spec.md:
  ~ 1 modified
Totals: + 0, ~ 1, - 0, → 0
Specs updated successfully.
Change 'a' archived as '2027-01-01-a'.
$ echo $?
0
$ openspec archive b --yes
Task status: ✓ Complete

Specs to update:
  auth: update
auth MODIFIED failed for header "### Requirement: Login" - current spec contains scenario(s) not present in the modified block: "Added by a". The modified block has 2 scenarios; the current spec has 2 scenarios. It adds 1 scenario not in the current spec: "Added by b". Refresh the change spec before archiving to avoid dropping scenarios.
Aborted. No files were changed.
$ echo $?
1
$ grep Scenario openspec/specs/auth/spec.md
#### Scenario: Valid password
#### Scenario: Added by a
```

`openspec/changes/b` stays active and unchanged. `--no-validate` does not bypass the check: `openspec archive b
--yes --no-validate` printed the same error and "Aborted. No files were changed."

## Validation of the stale change

```console
$ openspec validate b --strict
Change 'b' has issues
✗ [ERROR] auth/spec.md: MODIFIED "Login" omits scenario(s) the current spec still has: "Added by a". The modified block has 2 scenarios; the current spec has 2 scenarios. It adds 1 scenario not in the current spec: "Added by b". Copy the omitted scenarios into the MODIFIED block (a MODIFIED requirement replaces the whole block, so archive refuses to drop them).
$ echo $?
1
```

Before `a` was archived, `validate --strict` passed both changes: the conflict shows up only after the first
archive, so parallel child changes are still archived one at a time, each refreshed against the live spec.

## Note

`openspec archive --help` in 2.5.0 says "The CLI's deterministic spec merge is in maintenance mode"
(https://github.com/Fission-AI/OpenSpec/issues/2033) and points agents at the archive skill. uf calls the CLI, so a
future OpenSpec release may change this path; the `uf archive` scenario check is the guard that does not depend on it.
