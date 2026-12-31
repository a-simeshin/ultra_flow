# Engineering principles

Level A covers project readiness, B applies to each change, and T covers testing.
Core principles protect the workflow guarantees. Setup selects recommended
principles by default and leaves strict principles off. Mechanisms always run
within their scope.

B10 requires `okf-wiki`. For B11, the table shows the mode after opt-in.
The recommended testing rules block violations on added lines. For existing
code, CI compares counts against the base commit on the default branch.

Regenerate the table with `uf principles list --format md`. The table describes
the checks planned in the [backlog](backlog.md), including those still to come.

| ID | Principle | Level | Group | Default mode | Scope | Enforcement |
|---|---|---|---|---|---|---|
| human approval | A human approves the plan before work begins | B | core | block | core | Verify the approval phrase against the current change hash. |
| A1 | Each profile and path declares fast and full checks | A | core | block | any | `uf doctor` runs both `check.fast` and `check.full`. |
| A2 | Baseline failures are known before work starts | A | recommended | block | any | Rerun failures once at the base SHA to distinguish known failures from flaky tests. |
| A3 | The project has a formatter and a linter | A | strict | off | any | `uf doctor` detects both. The formatter runs on changed files after each builder. |
| A4 | Each change has its own branch and PR | A | recommended | block | any | Block builder commits on the default branch. |
| A5 | Checks produce machine-readable results | A | recommended | block | any | `uf doctor` runs the command and parses its report into the common schema. |
| A6 | One bootstrap command prepares a fresh checkout | A | recommended | block | any | `uf doctor` runs bootstrap and `check.fast` in a temporary clone. |
| B1 | Atomic changes add at most 200 lines to the profile's product | B | recommended | block | any | Split oversized plans. After the build, count added product lines in the diff and escalate overruns. |
| B2 | A check covers every scenario in the spec | B | core | block | any | `uf lint` checks scenario coverage in the change contract. |
| B3 | The check fails without the task's product changes | B | core | block | any | Temporarily revert the task's product files and run its check. |
| B4 | A change touches only declared files | B | core | block | any | `uf scope` compares changed paths with the tasks' `Files` lists. |
| B5 | Refactoring and behavior changes stay separate | B | strict | off | any | Require spec deltas or `skip_specs`. Reject edits to existing tests with `skip_specs`. |
| B6 | New dependencies require a decision with a version and documentation link | B | recommended | block | any | Reject manifest changes without a Dependencies section in `design.md`. |
| B7 | High-risk changes require class L review | B | recommended | block | any | Check for contract changes, schema changes, migrations and profile triggers. |
| B8 | No commented-out code or TODOs without issue links | B | strict | off | any | Scan added lines for commented-out code and unlinked TODOs. |
| B9 | The PR must pass CI before completion | B | recommended | block | any | `uf done` waits for green CI through the forge adapter. |
| B10 | Record divergence and human corrections as lessons | B | recommended | block | any | Only with `okf-wiki` installed, write lessons to the project knowledge base. |
| B11 | Code without comments | B | strict | warn | software | Tokenize added lines and flag comments except allowed directives and license headers. uf uses `block`. |
| T1 | Fast tests access no databases, networks or subprocesses | T | recommended | block | software | `uf doctor` checks tier separation. The project supplies runtime guards. T4 checks durations. |
| T2 | Each storage port has one in-memory fake that stores state without business rules | T | recommended | block | software | Use the layer map to reject new ports without a fake. |
| T3 | One contract suite runs against the fake and the real adapter | T | recommended | block | software | Run the suite against the real store when a port, fake or adapter changes. |
| T4 | Each fast test stays within its time budget | T | recommended | block | software | Compare JUnit XML durations with the configured budget, one second by default. |
| T5 | The number of tests executed never drops | T | recommended | block | software | Compare JUnit XML counts with the default branch. Require an explanation in `design.md` for removals. |
| T6 | Bad practices can only decrease | T | recommended | block | software | Scan added tests for mocks, call assertions, sleep and private access. Compare counts with the base SHA. |
| T7 | Time and randomness come through a port | T | recommended | block | software | Scan added service lines for direct clock reads and ID generation. |
| T8 | Real database tests verify database properties only | T | recommended | block | software | Require justification in `tasks.md` for each new slow test and review it under T14. |
| T9 | Each test has a timeout and the run has a watchdog | T | mechanism | block | software | The orchestrator enforces an external timeout and reports the failing test. |
| T10 | Temporary files stay outside the repository and ports are ephemeral | T | recommended | block | software | Require clean `git status --porcelain` after tests and reject added `localhost:<port>` literals in tests. |
| T11 | Architecture rules are executable and verification scripts have self-checks | T | strict | off | software | `uf doctor` looks for a layer linter. Self-checks introduce synthetic violations. |
| T12 | Tests neither write logs nor check log contents | T | strict | off | software | Scan added test lines for output and log capture tokens. |
| T13 | Tests follow Angry Tests style | T | strict | off | software | Scan added tests for one assertion with a message, verb-led names, fewer than 12 lines, no setup or teardown and no shared constants. |
| T14 | Test reviewer checklist | T | mechanism | block | software | Review failure cases, contract guarantees, test-only production code and database justifications during planning and verification. |
