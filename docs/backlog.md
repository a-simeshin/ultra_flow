# ultra_flow product backlog

Results of the 2026-12-31 grooming session. This document records the goal, the owner's decisions, engineering hygiene principles, and epics. All questions from the first round have been resolved, and the decisions appear in the owner decisions table.

## Goal

**The concept's end goal** (owner, 2026-12-31): an engineer states what needs to be done and gets consistent agent work, whether ultra_flow runs alone or together with any other solution. Every decision in this backlog is checked against that goal: does the agent's work stay consistent when any other framework is installed alongside?

Make ultra_flow a competitive alternative to [GSD Core](https://github.com/open-gsd/gsd-core) and [Superpowers](https://github.com/obra/superpowers) while keeping it as simple as possible. The workflow retains its original design.

1. Plan first, then implement.
2. If a task is too large, break it down and put each part through planning again.
3. The plan undergoes adversarial review before a human reviews and approves it.
4. In addition to context7, the workflow draws on an external knowledge source, the okf-wiki knowledge base with its search and write skills.

## Competitive comparison

Measurements were taken on 2026-12-31 using fresh repository clones.

| | ultra_flow | Superpowers | GSD Core | OpenSpec |
|---|---|---|---|---|
| Description | Gated workflow built on OpenSpec | Collection of skills for development practices | Context and phase management system | Specification format and CLI for changes |
| Size | 3 commands, 3 agents, about 13,500 lines, including about 9,000 lines of Java, React, and Python reference material | 15 skills, about 23,000 lines | About 70 commands, 45 agents, and 480,000 lines | TypeScript CLI (about 62,000 lines in `src`), 13 skills |
| GitHub stars | | About 346,000 | 12,800. The previous repository gsd-build/get-shit-done (64,000) was archived on 2026-06-26 | About 78,000 |
| Runtimes | Claude Code only | About 16 agents | About 10 | More than 30 assistants via skills |
| Installation | `curl \| bash`, copy `.claude/` into the project | Marketplace plugin | `npx @opengsd/gsd-core` | npm, Homebrew, curl, or Nix, then `openspec init` |
| Human approval | Strict. Only a human can approve, and approval is bound to the content hash | Consent in chat | Discuss and Verify steps defined in prompts | A human reviews the plan before coding. There are no fixed gates, so artifacts can change at any time |
| Plan review | Class L only | Self-review with a checklist | `gsd-plan-checker` and the cross-vendor review loop `plan-review-convergence` | None. `openspec-verify-change` uses a model to check the implementation against the artifacts |
| Decomposition | None | Suggests splitting the work if it spans several independent projects | Milestones and phases | None. Stores (beta) move planning to a separate repository for changes spanning multiple repositories |
| External knowledge | context7, Serena | None | MemPalace, `extract-learnings` | Live specs in `openspec/specs` and shared stores |
| Result verification | Scripts check scope, the build, and a test for each scenario | Prompts for TDD and verification-before-completion | Verifier agents | `validate --strict` checks artifact format. A model checks code conformance |

OpenSpec stands apart as a format and CLI rather than an agent workflow. It provides the foundation for the ultra_flow contract, including changes with WHEN/THEN scenarios, `validate --strict`, and `archive` to merge changes into live specs. It provides no enforcement through hooks, approval, or code checks. Skills, which are prompts, handle everything else.

Reviewing the OpenSpec 2.5 source revealed a risk (`openspec-parallel-merge-plan.md` at the repository root). If two active changes modify (`MODIFIED`) the same requirement, `archive` for the second silently overwrites the entire requirement, discarding the first change's scenarios without warning. The document does not say whether 2.5 fixed this defect. Verify this before E2 and E11. This directly threatens decomposition into parallel child changes, so the `uf` gate rejects two unarchived changes that modify the same requirement. Changes are archived one at a time and checked against the live spec.

The main distinction of ultra_flow is its deterministic gates. Approval is bound to a hash, each task has `Files` and `Tests`, and `change_scope` runs after each builder. Competitors put these rules in prompts that the model can bypass. This distinction is worth developing and demonstrating.

The backlog addresses the following weaknesses.

- The core idea is only half implemented. Only class L gets a review before human review, and there is no decomposition loop.
- The barrier to entry is high. OpenSpec, diagram-design, and uv are mandatory, and installation requires copying files instead of installing a plugin.
- Java, React, and Python references and validators tie the workflow to specific stacks.
- Effectiveness has never been measured.

## Positioning

All four tools follow the same plan, approve, and build workflow. The principles also have precedents in Karpathy's work, Angry Tests, and experience with URA. What distinguishes ultra_flow is who checks compliance with each rule.

| | Superpowers | GSD Core | OpenSpec | ultra_flow |
|---|---|---|---|---|
| Where the rule is defined | In a skill | In a command or agent prompt | In a skill, with the CLI checking the format | In a gate script |
| Who checks it | The model itself, if it remembers | A separate verifier model | The model. The CLI checks only the format | Code using a hook, `git status`, JUnit XML, and a hash |
| Can it be bypassed? | Yes, the model can skip the skill | Yes, the verifier can also make mistakes | Yes | Only by breaking the gate, which is visible |

In short, Superpowers teaches the agent, GSD manages its context, OpenSpec defines the plan format, and ultra_flow verifies the result.

**Tests are the guarantee** (in the owner's words on 2026-12-31, “Tests = the guarantee. That's exactly what we're aiming for”). The agent's work carries a guarantee when every link in the chain holds.

1. A check covers each scenario in the approved plan (B2).
2. The check has been proven to fail without the change and pass with it (B3).
3. The check lives in the project and runs in CI on every PR, and the check count never drops (T5, `uf ci`).
4. The check is trustworthy. The fake behaves like the real store because the same contract suite runs against both implementations (T3).

Disabling any link weakens the guarantee, as shown on the `Weakened guarantees` line. For other profiles, a “test” means a profile-specific check such as a dbt test, notebook execution, or ADR validation.

Two development rules follow.

1. Keep the workflow as thin as possible. Its value lies in the contract the gates rely on, with `Files` and `Tests` for each task and scenarios as acceptance criteria. The engine provides orchestration (E11).
2. Promote the guarantees over the workflow and substantiate them with E0 benchmark figures showing how many scope violations, unchecked scenarios, and tests that stopped running each gate catches.

### Gates as a separate layer

The gates form a separate layer (the `uf-gates` plugin and `uf` CLI) independent of both the workflow and the plan format.

- **Neutral contract.** The gates read their own contract in `.ultra_flow/contract.json` instead of OpenSpec files. It contains tasks with `Files`, `Tests`, and `Depends`, scenarios, class, limits, and the hash of the plan shown to the human. Currently, `change_gate.py` and `change_scope.py` parse `tasks.md` themselves and call `openspec validate`. This dependency will be removed.
- **The workflow produces the contract.** The ultra_flow analyst writes an OpenSpec change, and `uf contract <change>` converts it into the contract. This is the only adapter, and no others are planned for now.
- **No building on top of other systems.** Connecting the gates to GSD, Superpowers, or OpenSpec without the ultra_flow workflow is outside the backlog. A separate layer provides a clear boundary and makes testing easier. Integrations are not the goal. We can revisit them if the benchmark shows that the gates deliver benefits on their own.

### Coexistence with Superpowers, GSD Core, and OpenSpec

The four tools operate at different layers, so in principle they can coexist.

| | Layer | What it leaves in the project | Hooks | Enforcement |
|---|---|---|---|---|
| Superpowers | Agent behavior through brainstorming, TDD, debugging, and verification skills | Plans and specs in `docs/superpowers/` | Only `SessionStart`, which injects an initial prompt | Advisory |
| GSD Core | Full lifecycle and context, including phases, research, planning, execution, and verification | State in `.planning/` | `PreToolUse` and `PostToolUse`. It only warns about edits outside its own cycle and blocks only `git add -f` on the agent's branch | Advisory with verification by another model |
| OpenSpec | Plan format and change lifecycle | `openspec/` | None | Checks only the format |
| ultra_flow | Result verification through artifact gates | `.ultra_flow/`, changes in `openspec/` | All four events | Blocking |

Coexistence relies on how Claude Code runs all matching `PreToolUse` hooks in parallel. The strictest decision wins in the order `deny`, `defer`, `ask`, `allow` (hooks-guide documentation). Another plugin cannot allow an action that an ultra_flow gate denied.

There are three levels of coexistence.

1. **One machine, different projects. Always supported.** The ultra_flow adapter passes through all events in projects without `.ultra_flow/`, so GSD in one project and ultra_flow in another do not interfere.
2. **One project, complementary layers.**
   - **OpenSpec** is already built in. It defines the plan format, and ultra_flow executes and verifies the plan. If the agent runs the native `/opsx:apply` before approval, the gate blocks it.
   - **Superpowers** works as a collection of skills within ultra_flow steps. TDD reinforces B3, and debugging and verification before completion help the builder. There is one conflict. Its own sequence of brainstorming, planning in `docs/superpowers/plans/`, and execution creates no change, so the gate blocks the build without an approved plan. The ultra_flow initial prompt specifies precedence. In a project with `.ultra_flow/`, the change is the plan, and Superpowers skills run within individual steps.
   - **GSD Core** in the same project as ultra_flow introduces a second orchestrator. Its executors write code based on a plan in `.planning/`, and the ultra_flow gate blocks those writes. In practice, each project uses one of the two.
3. **Gates alone on top of another planner. The architecture allows it, but the backlog excludes it.** The gates read a neutral `contract.json`, so the `uf contract --from superpowers|gsd` adapter would be the only integration point. The “No building on top of other systems” decision rules it out for now. We will revisit it if benchmark E0 shows that the gates deliver benefits on their own.

`uf doctor` detects installed copies of Superpowers and GSD Core and reports which of the three levels applies to this project.

## Language rules

Owner decision dated 2026-12-31.

**The ultra_flow repository**

| Item | Language |
|---|---|
| Documentation (`docs/`, references, workflow prompts, configuration comments) | English only |
| Commit messages, PR descriptions, branch names | English |
| README | Three versions, `README.md` (English), `README.ru.md` (Russian), and `README.zh-CN.md` (Simplified Chinese). Each links to the other two |

English documents use the principle labels A1-A5, B1-B11, T1-T14.

**Users choose their language during installation.** The agent's first setup question asks which language the user prefers to work in. The default is English. The choice is stored in the user's `~/.config/ultra_flow/config.toml` (`language = "en"`) and determines the following.

- The language of agent messages during the workflow, including grooming questions, reports, and the `Weakened guarantees` line.
- The language of setup questions and output from `uf doctor` and `uf config list`.

The team collectively decides the language of artifacts in the project repository (changes, ADRs, PR descriptions). The project stores it in `.ultra_flow/config.toml` (`artifacts_language`). It defaults to English and follows the same update process as other project settings.

The ultra_flow prompts are written in English and receive the language through the `{{USER_LANGUAGE}}` placeholder, so the prompts require no translation.

## Owner decisions

| Question | Decision |
|---|---|
| OpenSpec | Remains mandatory because the change format, `validate --strict`, and `archive` already underpin the gates |
| Stack-specific references and validators | Move them into optional packages to keep the core stack-independent |
| External knowledge source | Ship okf-wiki as an additional plugin in the ultra_flow repository |
| Runtimes | Identify and support the ten most popular coding agents, plus GigaCode CLI |
| Engineering hygiene principles | Include them in the backlog. Users select them during installation by answering yes or no for each one |
| Code without comments | Include this as principle B11. Prohibit all comments, including doc comments and inline comments |
| B11 for ultra_flow itself | Apply it. Remove docstrings and `ponytail:` markers from hooks, move their meaning to `docs/`, and retain directives such as `# /// script` |
| B1 limit unit | The entire change, since that is what a human approves and reviews |
| Approval method | A human types a phrase in chat. The `UserPromptSubmit` hook records approval independently of the model |
| Autonomous mode | A human enables it by typing a slash command. Subsequent approvals require a PASS verdict from adversarial review |
| Review models | No fixed model. Several models from the current runtime can participate in one review. The `delegate` plugin is unused for now |
| Core principles | Human approval, B2, B3, B4, and A1 default to `block` (B3 joined the core because the guarantee comes from tests proven to fail). The 2026-12-31 decision allows disabling everything, including the core, and shows weakened guarantees in the change report, the PR, and `uf doctor` |
| Customization | Every capability is a module with `off`, `warn`, and `block` modes. Custom modules, profiles, and prompt slots require no fork. Weakening rules requires human approval |
| Python docstrings in the B1 count | Exclude them using the standard library's `ast`. Documentation does not count in any language |
| Execution | ultra_flow runs as a dynamic workflow. When the engine provides orchestration (Workflow in Claude Code, Hermes kanban), use its native mechanism |
| Knowledge | okf-wiki tags data. The context injector works with the local OKF knowledge base and its skills |
| Gates | A separate layer with a neutral contract, independent of OpenSpec. Integrations on top of GSD, Superpowers, and OpenSpec are outside the backlog |
| Scope of the rewrite | Rebuild the project from scratch as an engineering pipeline. Carry over the current hook logic as requirements only, without reusing the code |
| Core language | Python + uv. Separate tree-sitter grammar packages ship prebuilt wheels and work offline. Rust remains a fallback for any hot spot identified by measurement |
| Runtime adapters | Generate them from a single source, commit them to the repository, and check for drift |
| Live e2e across runtimes | Run locally for now and move to CI later |
| Applicability | Any repository task, including code, data marts, analytics, architecture, and documentation. The profile defines the discipline |
| Setup | The agent installs `uf`, connects the runtime, inspects the project, and proposes settings. They take effect only after a human approves them with a phrase in chat |
| Languages | Repository documentation, commits, and PRs in English only. README in English, Russian, and Chinese. Users choose their language during installation, with English as the default |

## All task types and agent-led setup

ultra_flow gives anyone working with an agent a consistent way to handle any repository artifact, including a data mart, analytical report, architecture decision, documentation, or code. Its audience extends beyond programmers to anyone who assigns work to an agent. The agent itself should handle setup.

### Universal and profile-specific concepts

The core knows nothing about the contents of the repository. Its concepts apply to every discipline.

| Core concept | Meaning for any project |
|---|---|
| Plan and human approval | A human sees what will change before work begins |
| Scope (`Files`) | The agent changes only declared files |
| Check (`Checks`) | Each scenario has a command that returns a verdict, such as a test, `dbt test`, a data quality check, notebook execution, or a documentation build |
| Check proven to fail | The check fails before the change and passes afterward |
| Review budget | A change stays within what a human can read. Exceeding the limit triggers decomposition |
| Artifact verification | `git status` and check output establish the result independently of the agent's report |
| Knowledge | Tags select team lessons and standards from OKF |

The **discipline profile** defines what counts as the product, how to verify it, and which rules to add. Like stack plugins, profiles install as packages. Each profile applies to specific repository paths, so one repository can use several profiles.

| Profile | Repository indicators | Product counted toward the review budget | Default checks | Profile-specific rules |
|---|---|---|---|---|
| `software` | `pom.xml`, `package.json`, `go.mod`, `Cargo.toml`, `pyproject.toml` | Code, contracts, configuration, infrastructure | Build, tests with JUnit XML, linter | B3-B11, T1-T14 |
| `data` | `dbt_project.yml`, SQL model directories, Airflow DAGs | SQL models, schemas, data contracts, DAGs | `dbt build --select state:modified+`, `sqlfluff lint`, dbt tests | Changing a data mart schema or contract raises the class to L. Compare query results before and after the change on test data |
| `analytics` | `*.ipynb`, report directories, queries | Notebooks (code cells), queries, written conclusions | Run the notebook from top to bottom on a fresh kernel | Trace every number in the conclusions to a cell or query. Notebook outputs must be deterministic or cleared |
| `architecture` | `docs/adr/`, C4 or Structurizr, `mkdocs.yml` | ADRs, diagrams, decision documents | Check that the ADR template is complete, links resolve, and diagrams render | Decisions include alternatives and consequences. Changes to accepted ADRs require new ADRs |
| `docs` | Markdown only | Documents | Markdown linter, link checker | None |

This clarifies two aspects of the principles.

- **B1 counts the profile's product.** For `software`, documentation is exempt from the limit. For `architecture` and `docs`, documentation is the product and counts toward the limit.
- **Each principle has a scope** covering the core, a specific profile, or any profile. B11 and T1-T14 apply to `software`. B2 and B3 are defined in terms of checks and apply everywhere.

### The agent handles setup and the human decides

The human tells the agent “install ultra_flow” or provides a link to `INSTALL.md`, written for agents. The agent then follows these steps.

1. **Install `uf`.** The agent runs `uv tool install ultra-flow`. If uv is missing, the agent asks the human first and then installs it using the official script.
2. **Connect the runtime.** The agent knows its current runtime and runs `uf install <runtime>` to install the adapter globally in the directory specified by the runtime descriptor. The session must then restart because hooks load at startup.
3. **Inspect the project.** The `/ultra_flow:setup` setup skill looks for profile indicators, reads CI configuration, `Makefile`, package scripts, and the README, identifies check commands, and runs each once to confirm that it works and the baseline is green (A2). If the directory is outside git, the agent proposes `git init` because artifact-based scope checks require it.
4. **Propose settings.** `uf init --propose` writes `.ultra_flow/setup.proposed.toml` with profiles and their paths, check commands, principles grouped and explained in the discipline's terminology, and B1 exclusions. The agent shows the proposal to the human and asks yes-or-no questions about each group of principles.
5. **Obtain approval.** The human replies with a phrase in chat. The `UserPromptSubmit` hook records approval bound to the proposal hash. Only then does `uf init --apply` write `.ultra_flow/principles.toml`. Without approval, the gate blocks the operation. This lets the agent handle all setup without silently disabling a principle.
6. **Run a self-check.** `uf doctor` verifies the enabled principles and tests enforcement by attempting a write outside scope, which must be denied. The agent presents the setup results to the human in a single table.

Every subsequent settings change follows the same sequence of proposal, approval by phrase, and application.

### Installation locations

| Level | Item | Location | Installer |
|---|---|---|---|
| Machine | `uf` command | `uv tool` installs `~/.local/bin/uf`, or on Windows `uf.exe` in `%USERPROFILE%\.local\bin` | Agent |
| Runtime | Adapter with skills, commands, agents, and hooks | Runtime directory from the descriptor. Claude Code uses the marketplace in user scope, GigaCode uses `~/.gigacode/extensions`, and others follow `runtimes/<id>.toml` | Agent via `uf install <runtime>` |
| User | OKF knowledge base path, review models, user language (English by default) | `~/.config/ultra_flow/config.toml`, or `%APPDATA%\ultra_flow\config.toml` on Windows | Agent during setup, with human confirmation |
| Project | Profiles, paths, check commands, principles, exclusions | `.ultra_flow/` in the repository, committed to git | The agent proposes, the human approves, and `uf init --apply` writes |

**The adapter installs globally and activates per project.** Hooks pass through all events if the project lacks `.ultra_flow/`. A single installation per machine therefore leaves other projects unaffected. For the same reason, the hooks do not affect development of ultra_flow itself as long as its repository lacks `.ultra_flow/`.

## Enabling and customizing features

Any ultra_flow capability can be disabled, relaxed, or replaced with a custom implementation without forking the project. Six rules make this possible.

### 1. Everything is a module with a common description format

Gates, principles, profiles, adversarial review, decomposition, engine execution, knowledge selection, the initial prompt, `delta.html`, and validators each have a `module.toml` manifest specifying its identifier, scope, subscribed events, parameters with defaults, and check command. Built-in ultra_flow modules ship in the package and use the same interface as custom modules. If a built-in module needs something the interface lacks, users will need it too, so the interface is extended. Built-in modules have no bypasses.

### 2. Each module has three modes

| Mode | Behavior |
|---|---|
| `block` | A violation stops work |
| `warn` | A violation appears in the change report and PR description, and work continues |
| `off` | The module does not run |

`warn` supports gradual adoption. The team can see how often a rule triggers before making it mandatory.

**Everything can be disabled, including the core** (owner decision dated 2026-12-31). Human approval, B2, B3, B4, and A1 default to `block` but can switch to `warn` or `off`. Any weakening of the core remains visible. Every change report and PR description includes the line `Weakened guarantees: approval off, scope warn`, and `uf doctor` displays it first.

### 3. Layered settings show the source of each value

Package defaults come first, followed by the profile, the user's `~/.config/ultra_flow/config.toml`, and the project's `.ultra_flow/config.toml`. Each layer overrides the preceding one. `uf config list` shows all modules, their modes and parameters, and the source layer for each value. Without this information, six months later nobody will know why a rule stays silent.

### 4. Relaxing rules requires a human, tightening them is unrestricted

Switching a module to `warn` or `off` or relaxing a parameter (raising the line limit or adding an exclusion) follows the setup process. The agent proposes, the human approves with a phrase, and `uf config apply` writes the settings. Change approval includes the final configuration hash. The agent can tighten rules independently by enabling a module, switching it to `block`, or lowering a limit. If human approval is disabled, relaxed settings take effect immediately but remain visible on the `Weakened guarantees` line.

### 5. Custom modules without changing ultra_flow code

| Addition | Implementation | Location |
|---|---|---|
| Gate or principle | `module.toml` and an executable in any language that reads JSON from stdin and writes a JSON verdict to stdout. For Python, use `uv run --script` with dependencies in the header | `.ultra_flow/modules/<id>/` or a package |
| Discipline profile | `profile.toml` (indicators, product, checks, module modes) and OKF knowledge pages | `.ultra_flow/profiles/<name>/` or a package |
| Prompt extension | Text in a named prompt slot such as `analyst.research` or `builder.before_finish`. Appending to the slot preserves the rest of the prompt, so ultra_flow updates keep customizations intact | `.ultra_flow/slots/<slot>.md` |
| Team knowledge | Tagged OKF pages | `.ultra_flow/knowledge/` or a shared OKF knowledge base |
| Runtime | A `runtimes/<id>.toml` descriptor. Code is necessary only if the hook format matches no known dialect | Package |

A package is a directory with the same subdirectories. Install it from git or PyPI with `uf pack add <source>`. This lets teams share their profiles and rules.

### 6. Custom rules also require proof

`uf new module|profile <name>` creates a scaffold with two fixtures, one example that must trigger the module and one that must leave it silent. `uf doctor` runs both for each enabled module. A module that misses its failing example cannot enter `block` mode. This applies the same “check proven to fail” principle to the checks themselves. The agent handles this work. The human says “add a rule prohibiting SELECT * in data marts.” The agent writes the module and fixtures, and the human approves.

### What we will not build

There is no custom rule DSL, no in-process plugins for `uf`, and no dedicated marketplace. All modules use one protocol, a process with JSON input and output. This works for any language and keeps module failures from crashing the core.

## Engineering hygiene principles

The workflow cannot operate in a project that lacks a single build command or already has a failing baseline. The gate has no reliable starting point. The principles therefore fall into two levels. Level A describes project readiness, and Level B defines rules for each change. Each principle has a scripted check. Otherwise, it remains a suggestion in a prompt.

### Level A: Project readiness

`uf doctor` checks this level. The workflow cannot start until the project meets all enabled principles at this level.

| # | Principle | Check |
|---|---|---|
| A1 | The build and tests each run with a single command, and the ultra_flow configuration declares both commands | `uf doctor` runs both commands |
| A2 | The baseline is green before work starts. The build and tests pass on a clean working tree | `uf check` checks the baseline before the first builder so the task does not take the blame for preexisting failures |
| A3 | The project has a configured formatter and linter | `uf doctor` looks for their configuration so tooling determines style independently of model preferences |
| A4 | Work takes place on a separate branch, with one branch and one PR per change | The gate blocks builds on the default branch |
| A5 | The test command produces a JUnit XML report | `uf doctor` runs the command and looks for the report, which T4 and T5 rely on |

### Level B: Every change

| # | Principle | Check | Current support |
|---|---|---|---|
| B1 | Atomicity. A change contains at most 200 lines of production changes across code, contracts, and configuration. Tests, comments, and the exclusions in “B1 counting rules” do not count | The analyst estimates each task's size during planning. After the build, `change_scope` counts lines using `git diff`. Exceeding the limit during planning triggers decomposition. Exceeding it after the build yields `ESCALATE` | No, class currently depends on file count |
| B2 | A test covers every scenario in the spec | `change_gate.py lint` | Yes |
| B3 | The test is proven to fail when run without the task's product changes | `change_scope` temporarily reverts the task's product files and runs its `Tests` | No |
| B4 | A change modifies only files listed in its tasks' `Files` | `change_scope` | Yes |
| B5 | Refactoring and behavior changes belong in separate changes | A change has either spec deltas or `skip_specs`. With `skip_specs`, modifying existing tests triggers rejection | Partial |
| B6 | A new dependency requires a decision in `design.md` with the version and a link to documentation from context7 | The gate rejects a manifest edit without a `## Dependencies` section in `design.md` | No |
| B7 | A contract change, database schema change, or migration raises the class to L and requires review | `change_scope` | Yes |
| B8 | The diff contains no commented-out code or TODOs without issue links | A scanner checks added lines. When B11 is enabled, this is a special case of B11 | No |
| B9 | Work is complete only when CI is green on the PR | `uf done` waits for `gh pr checks` | No |
| B10 | Record `DIVERGENCE` and human corrections as lessons in the knowledge base | Invoke the okf-wiki plugin's write skill if installed | No |
| B11 | Code without comments | A tokenizer-based scanner checks added lines, as detailed below | No |

### B1 counting rules

Everything counts toward the limit unless it is a test or appears on the exclusion list. Contracts and configuration affect the system just as code does. An incorrect timeout in `application.yaml` or a field in OpenAPI can break production as easily as a Java bug. There is therefore no list of counted formats, and new formats count without changes to ultra_flow.

Examples of what counts follow.

| Type | Examples |
|---|---|
| Code | `.java`, `.go`, `.rs`, `.py`, `.ts`, `.cpp` |
| Contracts | OpenAPI and AsyncAPI, `.proto`, `.graphql`, JSON Schema, Avro |
| Configuration | `application.yaml`, `.properties`, `.toml`, `.ini`, feature flag settings |
| Infrastructure | Kubernetes manifests, Helm values, Terraform, `Dockerfile`, CI workflows |
| Data schema | SQL migrations, Liquibase, Flyway |
| Dependency manifests | `pom.xml`, `package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod` |
| Production data | Dictionaries, translations, reference data in JSON or YAML |

The following items do not count.

| Exclusion | How it is identified |
|---|---|
| Tests and test resources | Stack-specific paths including `src/test/**`, `tests/**`, `__tests__/**`, `*_test.go`, `*.test.ts`, `*.spec.ts`, `test_*.py`, `testdata/**`, fixtures, and snapshots |
| Lockfiles | `package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`, `uv.lock`, `poetry.lock`, `Cargo.lock`, `go.sum` |
| Generated code | `linguist-generated` in `.gitattributes`, headers `Code generated ... DO NOT EDIT.` and `@generated` |
| Documentation | `*.md`, `docs/**` |
| The change itself | `openspec/**` |
| Comments and blank lines | Tokenizers for six languages, `ast` for Python docstrings, `#` in YAML, TOML, and `.properties`. JSON has no comments |
| Deleted lines | Only added diff lines count. A modified line appears as an addition in the diff and therefore counts |

Binary files contribute no lines. The analyst lists them in `proposal.md` so the reviewer can see them explicitly.

A large production data file (for example, thousands of lines of reference data) will hit the limit. Only a human can exclude it from the count. The list of B1 path exclusions is configured in `uf init` and stored in `principles.toml`. Like the other principles, it is protected against agent edits.

Path-based test exclusions cover standard Java, Go, Rust, Python, and JS layouts. Projects with nonstandard layouts add their own patterns to the same list in `uf init`.

### Selecting principles during installation

The agent proposes principles during setup, and the human chooses them. `uf init --apply` records the selection only after approval by a phrase in chat bound to the proposal hash (see “The agent handles setup and the human decides”). An agent that hits the line limit cannot disable the principle on its own.

- The selection is stored in `.ultra_flow/principles.toml` and committed to the repository because it is a team decision about the project, independent of personal preferences. Each principle records who selected it and when.
- The gate blocks agent edits to this file just as it currently blocks edits to `.openspec.yaml`.
- Change approval includes the file hash. Changing principles after approval invalidates that approval.
- `uf init --defaults` applies defaults for CI and noninteractive installation. Only a human or CI runs it, never the agent. Changes to the selection follow the same proposal, approval, and application process.
- The analyst's report at change handoff includes a line about principles, for example `Principles: 8 enabled, B5 and B8 disabled`. The reviewer can see which rules underpin the plan.
- `uf doctor` checks only enabled principles.

The native Claude Code plugin mechanism `userConfig` is unsuitable because its values are personal instead of project-wide and it works only in Claude Code.

Principles fall into three groups.

| Group | Principles | During installation |
|---|---|---|
| Core, default `block` | Human approval, B2, B3, B4, A1 | Presented as prerequisites for the ultra_flow guarantees. Relaxing them produces the `Weakened guarantees` line |
| Recommended, default yes | A2, A5, T1-T8, T10, B1 (including the line limit), B6, B7, B9, B10 (only with okf-wiki installed) | Yes-or-no question |
| Strict, default no | A3, A4, B5, B8, B11, T11-T13 | Yes-or-no question |

B11 defaults to off because it runs counter to conventions in most ecosystems and enabling it by default would put users off on their first `uf init`.

### B11: Code without comments

Supported languages include Go, Java, C++, Rust, JavaScript and TypeScript, and Python. The rationale lives in `proposal.md`, `design.md`, and OpenSpec specs. After `archive`, it becomes part of the live specs. A code comment duplicates these documents and goes stale first.

All types of comments are prohibited in added lines.

| Type | Example |
|---|---|
| Standalone line | `// calculate the discount` |
| Trailing comment after code | `total = sum(x)  # excluding VAT`, `i++; // next` |
| Block inside an expression | `call(a, /* timeout */ 30)` |
| Multiline block | `/* ... */`, or a string expression without assignment in Python |
| Doc comments | Javadoc `/** */`, rustdoc `///` and `//!`, godoc, JSDoc, Doxygen, Python docstrings |
| Commented-out code | `// oldCall(x);` |

Only toolchain directives that syntactically resemble comments are allowed. The allowlist is built into the core and cannot be configured.

| Language | Directives |
|---|---|
| Go | `//go:build`, `//go:generate`, `//go:embed`, `//nolint`, `// Code generated ... DO NOT EDIT.` |
| Rust | `// SAFETY:` (required by clippy `undocumented_unsafe_blocks`) |
| Java | None |
| C++ | None. `#pragma` and `#include` belong to the preprocessor |
| JavaScript, TypeScript | `// eslint-disable*`, `// @ts-expect-error`, `// @ts-ignore`, `/// <reference>`, `/* webpackChunkName */`, `// prettier-ignore` |
| Python | `#!` on the first line, `# -*- coding`, `# type: ignore`, `# noqa`, `# pragma: no cover`, `# /// script` |
| All languages | A license header at the start of the file if the project uses one |

Directives are also allowed at the end of a line, as in `x = f()  # type: ignore`, `foo() //nolint:errcheck`, `// eslint-disable-line`.

The following verification rules apply.

- Check only added diff lines. Existing comments remain, but when a builder changes a line with an existing comment, it removes the comment along with the line.
- Use a tokenizer because regular expressions mishandle `//` inside strings and URLs and directives at the ends of lines. Python's standard library `tokenize` is sufficient for Python. The other five languages use tree-sitter. Verify the API through context7 before adding the dependency.
- A side effect for B1 is that new lines contain no comments, so counting code in these languages requires no comment stripping.

The Rust and Go compilers do not require doc comments. The `missing_docs` lint in rustc defaults to `allow`, and only linters enabled in the project configuration check comments on exported Go names. A conflict arises only when the repository itself enables a rule requiring doc comments. `uf doctor` detects these rules and shows them to the human. It leaves the linter rule unchanged and the decision to the human.

| Language | What `uf doctor` looks for |
|---|---|
| Java | Checkstyle `MissingJavadocMethod` and `JavadocType`, `-Xdoclint` together with `-Werror` |
| Rust | `#![deny(missing_docs)]`, `clippy::missing_docs_in_private_items` |
| Go | `revive` with the `exported` rule in the golangci-lint configuration |
| Python | ruff `D1xx` rules (pydocstyle) |
| JavaScript, TypeScript | `eslint-plugin-jsdoc` with the `require-jsdoc` rule |

For a published library with B11 enabled, the documentation on docs.rs, pkg.go.dev, or in Javadoc will consist solely of signatures. This is a deliberate choice, and `uf init` issues a one-line warning about it.

## Testing principles

The sources are the 110 rules in Yegor Bugayenko's “Angry Tests” ([yegor256/at](https://github.com/yegor256/at), chapters 2, 3, and 6, packaged as a skill in [angry-tests-skill](https://github.com/Christian-SC26/angry-tests-skill)) and URA's test infrastructure (`sber/aihub/ura`, reviewed on 2026-12-31 at commit `8404fff48`). URA runs 5,341 unit tests and 712 contract tests without a database. A single contract suite running against both implementations guarantees that the fake behaves like the real store.

Of the book's 110 rules, the selection includes those that scripts can verify or that directly affect speed and reliability. Style rules form a separate strict set, T13. Rules requiring judgment go into the reviewer checklist (T14).

### Stack-independent verification

- **JUnit XML report.** pytest (`--junitxml`), Maven Surefire, Gradle, `go-junit-report`, `jest-junit`, and `cargo nextest` can produce this report. ultra_flow reads the number of tests executed and the duration of each test from it. Project readiness therefore includes **A5: The test command produces JUnit XML**.
- **The added-line scanner** uses the same tokenizer for six languages as B11. Lists of prohibited tokens (mock frameworks, `sleep`, reflection) live in stack plugins such as `uf-java`, `uf-python`, and `uf-react`. The core provides only the engine.
- **The layer map** is configured in `uf init`. It specifies path patterns for ports, adapters, and fakes, plus the command that runs the contract suite against the real store.

### Rules

| # | Principle | Source | Check | Group |
|---|---|---|---|---|
| T1 | The fast test tier accesses no databases, networks, or subprocesses | URA `AGENTS.md:18`, `tests/unit/conftest.py`, book 3.23 | Per-test time budget from JUnit XML (T4). The project installs its own runtime guards, and `uf doctor` checks that fast and slow commands are separate | Recommended |
| T2 | Each storage port has one in-memory fake that holds state and contains no rules. Rules live in the service | URA `AGENTS.md:16`, `tests/support/memory/` | The gate rejects a diff that introduces a port according to the layer map without a corresponding fake | Recommended |
| T3 | **One contract suite runs against both the fake and the real adapter. The real implementation runs automatically** when the diff touches an adapter, fake, or port | URA `tests/contract/conftest.py:1-14`. URA's gate omits the real implementation, the biggest gap in its guarantee | During final verification, `smart_build` runs the project's contract command against the real store only if the diff matches the layer map | Recommended |
| T4 | Each fast test stays within its time budget | Book 3.1 and 3.34 (100 ms), URA allows 5 seconds of CPU time per test | Durations from JUnit XML. Set the budget in `uf init`. The default is 1 second | Recommended |
| T5 | The number of tests executed never drops | URA `tests/case-count.txt`, `scripts/gate.sh:68-70`, book 2.19 | Compare the executed test count from JUnit XML with the default branch baseline. A drop is allowed only if `design.md` explains the test removal | Recommended |
| T6 | A ratchet allows only reductions in bad practices, including mock frameworks, call assertions, real `sleep` calls, and private member access | URA `tests/unit/tooling/test_unit_level_rules.py:51`, book 2.13, 2.20, 2.28, 3.15, 3.27, 3.28 | These tokens are prohibited in added test lines. Their count in existing code is stored in the repository and can only decrease | Recommended |
| T7 | Time and randomness come through a port. The service never reads the system clock or generates IDs itself | URA `AGENTS.md:15`, `shared/clock.py`. URA does not enforce this rule, and the review found 8 violations | Prohibit tokens such as `now()`, `uuid4()`, and `System.currentTimeMillis` in added lines of service-layer files identified by the layer map | Recommended |
| T8 | A test may use a real database only to verify a database property such as locking, a race involving a constraint, isolation, or a foreign key | URA `AGENTS.md:18`, book 3.1 | Each new slow-tier test requires a line of justification in `tasks.md`. The reviewer checks it under T14 | Recommended |
| T9 | Each test has a timeout, and the run has a watchdog | Book 3.14 and 3.43. URA documents the rule but has not configured it | `smart_build` runs project commands with an external timeout. Exceeding it produces `build: FAILED` and identifies the test | ultra_flow mechanism, default `block` |
| T10 | Temporary files belong in a temporary directory outside the repository. Ports are ephemeral | Book 3.10 and 3.38 | The gate rejects a run if `git status --porcelain` produces any output after tests. Added test lines cannot contain `localhost:<port>` literals | Recommended |
| T11 | Project architecture rules are executable, and each verification script has a self-check using a synthetic violation | URA `tests/unit/tooling/`, import-linter, book 6.28 | `uf doctor` looks for layer linter configuration (import-linter, ArchUnit, dependency-cruiser, eslint-plugin-boundaries). The ultra_flow gates also get self-checks | Strict |
| T12 | Tests neither write logs nor check log contents | Book 2.24, 3.12, 3.37 | Prohibit output and log capture tokens (`print`, `System.out`, `console.log`, `caplog`, `LogCaptor`) in added test lines | Strict |
| T13 | Angry Tests style requires one assertion per test with a message, no `setUp` or `tearDown`, no shared constants, a test name forming a sentence starting with a verb, and fewer than 12 lines per test | Book 2.1, 2.2, 2.9, 2.10, 2.11, 2.14 | Scanner for added test lines | Strict |
| T14 | Test reviewer checklist. The test reproduces a bug or contract violation instead of exercising the happy path. It checks contract guarantees and vulnerable points. Production code contains no test-only code. The justification for a database test holds up | Book 2.16, 2.17, 2.22, 3.5, URA `AGENTS.md:18` | `plan-reviewer` during planning and `validator` after the build | ultra_flow mechanism, default `block` |

B3 (test proven to fail) is already part of Level B and covers URA's rule “always verify that the test fails on broken code” (`AGENTS.md:63`), which URA enforces only by convention.

### Project-wide enforcement

Hooks constrain only the agent. To enforce testing principles across the project, including human PRs and code predating ultra_flow, the same module code runs checks at four points.

| Checkpoint | When | What it checks | Who runs it |
|---|---|---|---|
| Setup | `/ultra_flow:setup` and `uf audit` | Snapshot of current test health, including test count, durations, violations found for each T rule, and candidates for the layer map | Agent during setup, human on demand |
| Agent change | After each builder and before handoff | Added diff lines, JUnit XML from the run, contract suite against the real store when the diff matches the layer map | ultra_flow hooks and orchestrator |
| Project CI | Every PR, regardless of author | Same checks as for a change, plus ratchet comparison against the default branch | The `uf ci` job the agent adds during setup |
| Local commit | Optional | Fast checks using the added-line scanner | git hook `pre-commit` via `uf hook git pre-commit` |

**CI is the primary checkpoint.** Without the `uf ci` job, the rules bind only the agent, and a human can bypass them in a single PR. Setup therefore proposes a job for the detected CI system (GitHub Actions, GitLab CI), and `uf doctor` warns if it is missing.

**Existing code does not block adoption, but it cannot get worse.** Setup writes a snapshot to `.ultra_flow/ratchet.json` containing counts of bad practices (T6, T7, T12), the number of tests executed (T5), a list of slow tests over budget (T4), and ports without fakes (T2). The following rules then apply.

- Violations in added lines are prohibited immediately. The module determines the enforcement mode.
- A counter in `ratchet.json` can only decrease. When it drops, the PR updates the file in the same diff.
- `uf ci` verifies that the file matches the actual counts and is no worse than the default branch version (`git show <base>:.ultra_flow/ratchet.json`). CI never commits anything itself.
- An increase in a violation count or a drop in test count weakens the guarantee. It requires an explanation in `design.md` and human approval, and CI shows it in the `ratchet.json` diff.

This lets a project with a thousand mocks in its tests adopt ultra_flow the same day. From then on, the mock count can only decrease.

**Where each rule is checked**

| Rule | Added lines | JUnit XML | Ratchet | Command execution | Review |
|---|---|---|---|---|---|
| T1 Fast tier without database or network access | | Time budget | | `uf doctor` checks that fast and slow commands are separate | |
| T2 A fake for each port | New port without a fake | | Ports without fakes | | |
| T3 Contract suite on both implementations | | | | Real implementation when the diff matches the layer map | |
| T4 Fast test budget | | Durations | Slow tests | | |
| T5 Test count never drops | | Executed test count | Test count | | |
| T6 Bad practices | Profile tokens | | Counters | | |
| T7 Time and randomness through a port | Service-layer tokens | | Counter | | |
| T8 Database tests only for database properties | New slow test without justification | | | | T14 |
| T9 Timeout and watchdog | | | | External timeout for each command | |
| T10 Temporary files and ports | Port literals | | | `git status --porcelain` after tests | |
| T11 Executable architecture rules | | | | `uf doctor` looks for a layer linter | |
| T12 Tests without logging | Output tokens | | Counter | | |
| T13 Angry Tests style | Test scanner | | | | |
| T14 Reviewer checklist | | | | | `plan-reviewer`, `validator`, PR template for humans |

For human PRs, the T14 checklist goes into the PR description template that setup adds alongside the CI job.

**Profiles.** The T rules belong to the `software` profile. Other profiles define their own verification rules using the same mechanisms. For example, `data` requires a dbt test for each modified model and a ratchet for untested models. `analytics` requires notebook execution and a ratchet for notebooks that fail to run on a fresh kernel.

### Decisions when reconciling sources

- **Where fakes live.** The book puts them in production code, while URA puts them in `tests/support/`. We follow URA so fakes stay out of the distribution and rule 2.22 from the book, “no test-only code in production code,” holds without exceptions.
- **Fast test budget.** The book allows 100 ms and URA allows 5 seconds of CPU time. The default is 1 second of wall-clock time so the rule survives the first `uf init` in a typical project. Adjust the budget in `uf init`.
- **Mock frameworks.** New tests prohibit them immediately, and a ratchet reduces existing usage. As with B11, a single change cannot require rewriting the entire project.
- **Conflict between rules 2.2 and 2.23 in the book.** We resolve “one assertion per test” versus “assertions at every scenario step” the same way the skill does. “One” means one assertion, and multistep scenarios belong in the slow tier. This makes T13 a strict rule, disabled by default.
- **Material omitted from the book.** Intentionally flaky tests (3.2), retries for unstable behavior (3.19), Hamcrest (2.31), PowerMock specifics, and all of chapter 6 except 6.28. Chapter 6 covers tool selection (fuzzing, mutation testing, load testing) rather than properties of a diff. It belongs in stack plugins.

## Execution on the native engine

ultra_flow defines the contract, including the change, tasks with `Files` and `Tests`, gates, and approval. The engine adapter decides how to execute tasks using the engine's own capabilities. This follows the rule “look for native features first when building on another system.”

| Engine | Task execution | Decomposition |
|---|---|---|
| Any runtime without orchestration | One builder at a time, as today | Child changes run sequentially |
| Claude Code with the Workflow tool | A workflow script that `uf` generates from `tasks.md` runs independent tasks in parallel in separate worktrees and checks `uf scope` in each task's worktree afterward | Child changes are drafted in parallel, and a human approves each one |
| Hermes | Kanban cards represent tasks or child changes, with links between cards representing dependencies | The parent change becomes an epic card with child cards |

Workflow control flow is deterministic. The script generated by `uf` defines loops, branches, and retries independently of the model.

To support parallel execution, `tasks.md` gains a `Depends:` field listing tasks that must finish first. Tasks without dependencies and with disjoint `Files` run in parallel. The rest run sequentially. Overlap in `Files` is checked by `uf`.

Human approval stays outside the workflow because the script cannot pause to wait for a human response. The workflow therefore runs only for an already approved change or in autonomous mode.

The preimplementation spike must verify the following.

- Determine whether project hooks (`PreToolUse` for Write and Edit) fire for tools used by agents inside the workflow and how to run `uf scope` between agents. The workflow script lacks filesystem access, so a separate agent performs the check by running only that command and returning its output according to the schema.
- Check whether OpenSpec 2.5 fixed the parallel archiving defect described in `openspec-parallel-merge-plan.md`.
- For Hermes kanban, determine how to create cards and dependencies, which statuses cards have, how the owner approves a card, and how the adapter learns of every outcome, including success.

## Knowledge: OKF tags and the context injector

Stack standards currently live in `.claude/refs/` in a custom format with sections marked up as `<!-- section:x tags=a,b -->`. The `context_router.py` script selects them by task tags. Replacing this format with OKF gives all knowledge sources a single format and router.

- **The unit of knowledge is an OKF page** with tags in its front matter. OKF tags apply to files, so a note that needs independent selection lives in a separate file. The wiki currently groups project notes as sections of one file, `knowledge/<project>-notes.md`. Tag-based selection requires splitting them into files. This is a bulk edit to the owner's active memory and requires a separate task with a migration script and checks before and after migration. First verify whether the OKF specification supports section-level tags. If it does, there is no need to split the files.
- **The tag dictionary** lives in the OKF knowledge base itself. `okf_reindex.py` reports unknown tags as problems, and publication fails. Without a dictionary, tagging one note `testing` and another `tests` would route the knowledge to different tasks.
- **The write skill assigns tags.** wiki-write selects tags from the dictionary and explicitly adds any new tag to it.
- **The injector** (`uf context`, formerly `context_router.py`) reads layers from the bottom up, starting with stack plugins (OKF pages inside the plugin), then the local OKF knowledge base (configured path, defaulting to the base with the installed skills), and finally the repository layer (`.ultra_flow/knowledge/`, also OKF). As today, a page is selected when the task tags include all of its tags. Selection is deterministic and requires no model.
- **The analyst uses the OKF knowledge base skills.** During research, the analyst searches the knowledge base with the read skill (project page, notes, topic search) and uses the write skill to record tagged lessons after `DIVERGENCE` and human corrections. The injector selects knowledge for the builder, while the skills let the analyst search freely.
- Convert the `.claude/refs/` references to OKF pages in stack plugins and remove `section_loader.py` and the section markup.

## Architectural implications of multiple runtimes

The gates currently rely on Claude Code hooks, and `/approve` is protected by the `disable-model-invocation` flag. Other agents implement hooks differently. For example, GigaCode CLI passes `tool_name` to the hook as `agent`, so a check for `tool_name == "Agent"` silently misses the call. Before adding other runtimes, move gate logic into a single CLI.

- Rewrite `uf approve | check | lint | scope | size | init | doctor | done` from scratch using the behavior of `change_gate.py` and `change_scope.py` as requirements.
- Each runtime's hooks become thin adapters that normalize the tool name and call `uf`.
- The `UserPromptSubmit` hook records approval, as detailed in the next section.

## Approval by phrase in chat

The human reads the submitted change and replies to the agent with an ordinary phrase such as “I agree, looks good.” The model cannot forge this approval because a hook records it independently of the agent.

1. The analyst submits the change. `uf` marks it as awaiting approval and stores the hash of the content shown.
2. The `UserPromptSubmit` hook receives the exact message text and the `source` field. A value of `user` means a human typed the text in the input field. It rules out text injected by the system, a loop, or a schedule.
3. If a change awaits approval, `source` equals `user`, and the message is affirmative, the hook records approval bound to the hash and adds the line `APPROVED <name>` to the agent's context.
4. An affirmative message is a short message from a list of phrases (yes, I agree, OK, approved, looks good, lgtm, go, approve) without “but” or any other requests. A message such as “I agree, but remove X” counts as feedback. The analyst revises the change and requests approval again.

Claude Code hook types confirm that the hook input includes `source` and the message text. Qwen Code and GigaCode CLI provide the `UserPromptSubmit` hook. The E7 spike will check whether they pass `source`.

A human enables autonomous mode for a change or session by typing a slash command such as `/ultra_flow:auto`. Because a human types the command, the `UserPromptSubmit` hook sees it too. In this mode, a PASS verdict from adversarial review grants approval. The approval record identifies it as automatic and specifies which human message authorized it. Benchmark E0 also requires this mode.

## Technical architecture

See the diagram in [docs/rebuild-architecture.html](rebuild-architecture.html). This section describes the rebuilt project's stack, repository layout, event path from runtime to gate, state, installation, tests, and CI. The decisions draw on a 2026-12-31 analysis of how GSD Core 1.26, Superpowers 7.1, and OpenSpec 2.5 ship to different runtimes.

### How competitors support multiple runtimes

| | GSD Core | Superpowers | OpenSpec 2.5 |
|---|---|---|---|
| Source | Markdown in the Claude Code dialect | Neutral SKILL.md | TypeScript templates |
| Runtime registry | One `capability.json` per runtime, 19 runtimes | One manifest directory per runtime | `AI_TOOLS` table and `skills` package |
| Adaptation | Install-time converters, tool maps, regex substitutions in text | Unchanged text with a separate tool map file | One header for all runtimes |
| Hooks | One Claude protocol and an adapter per host | One shell script with output format determined by environment variables | None |
| Drift and user edits | SHA manifest, copies of the original and edited versions, three-way merge | Version checks only | Hash in a lockfile, fingerprints of past releases, terminal approval |
| Generated output tests | 19 golden installation trees | Hook output structure | Pinned SHAs, upgrades from previous releases |
| Live runtime test | None | Claude `-p` only | None |

We adopt runtime descriptors as data (GSD), adapters as pure formatters (OpenSpec), the rule “a skill names the action instead of the tool” (Superpowers), golden installation trees, a hash manifest that preserves user edits, and approval for global writes over edited files.

We exclude regex rewrites of runtime-specific text, a monolithic 16,700-line installer, dozens of host behavior flags, tool maps in two places, handwritten YAML and TOML emitters, runtime detection by environment variables, and multiple generations of output formats.

We will add two things none of these tools provides. Each runtime gets a live test, and the hook layer is tested against recorded real events.

### Stack

- **Python 3.12+ and uv.** The `ultra-flow` package on PyPI provides the `uf` command. A pure wheel (`py3-none-any`) allows a single build for all operating systems.
- **Dependencies** include `tree-sitter` and six grammar packages (`tree-sitter-go`, `-java`, `-cpp`, `-rust`, `-javascript`, `-typescript`) with prebuilt abi3 wheels for Windows, macOS, and Linux. Python uses the tokenizer and `ast` from the standard library. Every new dependency goes through B6.
- **Installation** uses `uv tool install ultra-flow` or `uvx ultra-flow init`. uv creates `uf` on `PATH`, named `uf.exe` on Windows, so hooks invoke `uf` directly on all three operating systems.
- **Restricted environments** require a system Python installation or `UV_PYTHON_INSTALL_MIRROR`, plus a PyPI mirror. `uf doctor` checks both requirements and explains what to configure.
- **Startup cost** is about 40 ms per hook invocation, or 10-20 seconds per change. If measurements identify a hot spot, move it into a Rust module using maturin.

### Repository layout

```
src/ultra_flow/
  cli.py              uf commands
  contract/           contract model and OpenSpec adapter (uf contract)
  gates/              approve, scope, size, lint, done and principle gates
  principles/         principle registry, uf init, uf doctor
  scan/               line counting and comment detection by language
  junit.py            JUnit XML parsing
  context/            OKF knowledge injector (uf context)
  hooks/              event normalization; dialects/<runtime>.py
  engines/            sequential, claude_workflow, hermes_kanban
  render/             adapter generation from flow/ using descriptors
flow/                 neutral source: commands, agents, skills
runtimes/<id>.toml    runtime descriptor
adapters/<id>/        generated from flow/ and runtimes/, committed to git
shims/                thin plugins: JS for OpenCode, pi, oh-my-pi, dsh; Python for Hermes
packs/                uf-java, uf-python, uf-react: OKF pages, linter packages, token lists
plugins/okf-wiki/     read and write skills, tag dictionary
bench/                E0 benchmark tasks and runner, live e2e across runtimes
tests/
.claude-plugin/marketplace.json
```

### Adapter source and generation

- **The source is neutral.** Text in `flow/` names actions and uses placeholders such as `{{TOOL:read}}`, `{{CMD:approve}}`, `{{HOME}}`, and `{{INSTRUCTIONS_FILE}}`. Values come from the descriptor without regex rewrites.
- **The runtime descriptor** (`runtimes/<id>.toml`) stores the configuration directory and its environment variable, local directory, artifact layout by type and scope (global, local), formatter name, command invocation style (`/x`, `$x`, `/skill:x`), available hooks, event dialect, tool map, and hook failure behavior.
- **The formatter is pure.** It takes a content model and returns a path and text. Serializers write YAML, TOML, and JSON.
- `uf build-adapters` writes `adapters/`. The drift check `uf build-adapters --check` fails if the committed output differs from the generated output.

### Event path

```
runtime --JSON--> uf hook <runtime> <event>
                    dialects/<runtime>.py: input -> event
                    event {kind, tool, input, agent, source}
                    gates -> verdict {allow | deny | context, reason}
                    dialects/<runtime>.py: verdict -> runtime output
```

- The hook command explicitly specifies the runtime without inferring it from the environment.
- `kind` takes the values `session_start`, `prompt`, `pre_tool`, `post_tool`, `stop`. The descriptor map normalizes `tool` to a canonical name, so `agent` from GigaCode and `Agent` from Claude Code produce the same event. `agent` can be `main`, `sub`, or `unknown`. `source` identifies where the text came from if the runtime supplies it.
- Each gate declares whether to allow or deny an action if the gate fails. Approval and scope gates fail closed. Context hints stay silent on failure.
- Runtimes with plugins (OpenCode, pi, oh-my-pi, dsh) get a JS shim that calls `uf hook` and converts `deny` into a native denial. The Python plugin for Hermes calls the core directly.
- The initial workflow prompt follows the Superpowers pattern. Inject it once into the user message, keep it out of the system message and subagent sessions, and reinject it after context compaction. This preserves the prompt cache.
- The primary gate still verifies the artifact after the builder returns (`git status`, build, JUnit XML). Intercepting calls provides additional protection.

### State

| Path | Contents | In git |
|---|---|---|
| `.ultra_flow/principles.toml` | Selected principles and parameters. The agent cannot edit this file, and approval includes its hash | Yes |
| `.ultra_flow/changes/<name>/contract.json` | Change contract | Yes |
| `.ultra_flow/changes/<name>/approval.json` | Approval hash, approver, authorizing message, and whether approval was manual or automatic | Yes |
| `.ultra_flow/ratchet.json` | Bad practice counters for the T rules | Yes |
| `.ultra_flow/runs/` | Run logs, gate output | No |
| `<runtime directory>/ultra_flow-manifest.json` | SHA of each installed file | No |

### Installation and user edits

- Prefer the runtime's native channel, such as the Claude Code marketplace, Gemini extension, Codex plugin, pi package, or Hermes plugin. For other runtimes, use `uf install <runtime> [--global | --local] [--dry-run]`.
- Installation writes a hash manifest. If the user edited an installed file, the update preserves the edit alongside the new original, reports it, and refuses to overwrite the file without `--force`.
- On Windows, local installation copies files because links do not survive a colleague's git checkout.
- Fix the output format from the first version to avoid accumulating fingerprint tables for older releases.
- Keep the version synchronized across all manifests. `uf release --check` fails on any mismatch.

### Test levels

| Level | What it checks | Where |
|---|---|---|
| Unit | Contract, B1 counting rules, comment detection using fixtures for each language, every gate | pytest, CI |
| Dialects | Recorded real events from each runtime (`tests/dialects/<runtime>/*.json`) produce the expected event and output | pytest, CI |
| Golden trees | List of installed files and hashes for each runtime and scope | `uf build-adapters --check`, CI |
| Own gates | ultra_flow passes its own gates, including B11 | CI |
| Upgrade | Install the previous release in a temporary HOME, upgrade to the current release, and verify that user edits survive | pytest, CI |
| Live e2e | For each installed runtime, install in an isolated HOME, run headless, check the output for a unique initial prompt marker, and verify that a write outside `Files` is denied | `bench/live.py`, locally |
| Benchmark | Epic E0 | `bench/`, locally |

Live e2e runs record events for the “Dialects” level so CI tests rely on real formats instead of documentation. The target for the first four levels is under one minute.

### Development isolation and the test sandbox

Development of ultra_flow takes place in Claude Code, so hooks from the working tree must stay out of the development session. Currently, they affect it. The repository's `.claude/settings.json` loads `change_gate.py`, which blocks commands in the session itself.

Other projects handle this as follows (verified against clones on 2026-12-31).

| | Hooks without an agent | Live agent run | Environment isolation |
|---|---|---|---|
| Superpowers | Run the hook under `env -i` with a temporary `HOME` for each runtime | `claude -p --plugin-dir <repo>` in a temporary project. Multiple runtimes run in tmux in a separate evals repository | `HOME` and `XDG_CONFIG_HOME` for OpenCode. Claude runs include user plugins |
| GSD Core | Unit tests and golden installation trees in a temporary directory | None | `CLAUDE_CONFIG_DIR` and `HOME` point to a temporary directory |
| OpenSpec | CLI e2e | None | `XDG_CONFIG_HOME`, `XDG_DATA_HOME` |

All three repositories omit product hooks from `.claude/settings.json`. The product lives in a plugin directory and loads only after the developer installs it.

A live run on Claude Code 2.1.330 confirmed the following.

- In a temporary git project, `claude -p --plugin-dir <adapter> --setting-sources project` loads only that plugin and the built-in `cc-plugin-*` plugins. User plugins and hooks stay unloaded, and authentication works. Plugin hooks fire (`UserPromptSubmit`, `PreToolUse`) with the full JSON input.
- Pointing `CLAUDE_CONFIG_DIR` to a temporary directory disables authentication. Full isolation requires `CLAUDE_CODE_OAUTH_TOKEN` from `claude setup-token`.
- In `-p` mode, `UserPromptSubmit` lacks the `source` field. The approval gate treats a missing `source` as evidence of nonhuman input. Approval by phrase is tested only through an interactive tmux run.

GigaCode CLI reads hooks only from `.gigacode/settings.json` and ignores `.claude/`, while Claude Code ignores `.gigacode/`, so the runtimes do not interfere with each other.

The following rules apply.

1. **Keep the product outside the repository's `.claude/`.** The ultra_flow hooks, commands, and agents live in `adapters/<runtime>/`. The repository's `.claude/` retains only development settings, including permissions and a ban on reading `.env`.
2. **Use only released versions for dogfooding.** Developers can use ultra_flow to work on ultra_flow itself through an installed marketplace release. The working tree must never affect the development session.
3. **Run sandbox** `bench/live.py <runtime> <scenario>` copies a fixture from `tests/fixtures/projects/<name>` to a temporary directory initialized with `git init`. Install the adapter from the working tree (Claude Code uses `--plugin-dir` and `--setting-sources project`, GigaCode copies it into the fixture's `.gigacode/`). A spy plugin records all events in `events.jsonl`, which also supplies recorded events for dialect tests. Verify the result against the artifact using `git status`, `.ultra_flow/`, and the gate denial in the output.
4. **Prototype scenarios** for Claude Code and GigaCode verify that writes outside `Files` are denied, writes before approval are denied, and the initial prompt reaches the model (verified by a unique marker). Test approval by phrase separately in an interactive tmux session on Claude Code only.

### CI and release

- GitHub Actions uses a matrix of Ubuntu, macOS, and Windows with the minimum and latest Python versions. Jobs run ruff, pytest, `uf build-adapters --check`, the project's own gates, and `uf release --check`.
- Live e2e will move to CI later because it requires runtime CLIs and keys.
- A release tag triggers a wheel build, publication to PyPI via trusted publishing, and an update to the Claude Code marketplace.

## Epics

Execution order is E8, E9, E10, E1, E2, E3, E5, E12, E11, E0, E7. E3 precedes E5 so stack plugins can supply knowledge in OKF from the start.

| # | Epic | Value | Cost | Scope |
|---|---|---|---|---|
| E8 | Gate core in the `uf` CLI | High | M | Start with “Development isolation and the test sandbox” and a prototype on Claude Code and GigaCode. Implement modules with `module.toml` and modes `off`, `warn`, `block`, layered settings and `uf config list` showing value sources, a JSON module protocol over stdin and stdout, prompt slots, `uf new` with failing and passing fixtures, and `uf pack add`. Write built-in gates as modules. Build the `ultra-flow` package in Python with uv as described in “Technical architecture”, including the layout, `uf hook` with dialects, runtime descriptors, `uf build-adapters --check`, and CI on three operating systems. Implement the `uf-gates` layer with the neutral `.ultra_flow/contract.json` contract and the `uf contract` adapter for OpenSpec. Move gate logic to the CLI, support approval by phrase in chat through `UserPromptSubmit`, autonomous mode through a human-entered slash command, and thin hook adapters. This is a prerequisite for E7 and the target for all new gates from the outset |
| E9 | Engineering hygiene principles | High | M | Remove comments from ultra_flow itself under B11. Add `docs/principles.md` with a table of principles, enforcement mechanisms, and strictness. Implement agent-led setup with `INSTALL.md` for agents, the `/ultra_flow:setup` skill, `uf install <runtime>`, `uf init --propose` and `--apply` after approval by phrase, and a test denial in `uf doctor`. Let the adapter pass through events in projects without `.ultra_flow/`. Define the scope of each principle. Protect `principles.toml` against agent edits and include its hash in approval. Use `uf doctor` for A1-A4 and linter conflicts with B11. Add gates for B1, B3, B5, B6, B8, B9, B11 and a principles line in the analyst's report |
| E10 | Testing principles | High | M | Implement project-wide enforcement with `uf audit` taking a snapshot during setup, `ratchet.json` checked against the default branch, a `uf ci` job and PR template with the T14 checklist added to the project during setup, and `uf hook git pre-commit`. Implement A5 and rules T1-T14 from “Testing principles”, including a layer map in `uf init`, JUnit XML parsing, automatic execution of the contract suite against the real store, a ratchet for bad practices, token lists in stack plugins, and the reviewer checklist |
| E1 | Adversarial review before approval | High | S | Run `plan-reviewer` inside `/ultra_flow` for class S and above. Record the verdict in `review.md` and include it in the hash. Allow up to two review and revision cycles, then send unresolved comments to the human. Remove the hardcoded model from agents (`model: opus`). Configure reviewers in `uf init` as a list of models from the current runtime, defaulting to the session model alone. Each model reviews the plan independently. A FAIL from any model sends the plan back for revision |
| E2 | Decomposition | High | M | When the B1 limit or class threshold is exceeded, the analyst writes a parent change with a `## Sub-changes` list. Each child change goes through its own planning, review, and approval. `smart_build` refuses to execute the parent change |
| E5 | Plugin packaging and marketplace | High | S | Turn the repository into a marketplace with plugins `ultra_flow` (core), `okf-wiki`, `uf-java`, `uf-python`, `uf-react`. Move references and linter packages into stack plugins. Require `delta.html` only for classes M and L. Make diagram-design optional for XS and S. Remove claude-hud from the README. Prefix plugin commands, for example `/ultra_flow:approve` |
| E3 | okf-wiki plugin, tags, and injector | High | L | Implement “Knowledge: OKF tags and the context injector” with a tag dictionary and validation in `okf_reindex.py`, tagging in the write skill, `uf context` over the local OKF knowledge base, conversion of references to OKF, and wiki note migration if needed. Replace the hardcoded path `~/IdeaProjects/wiki` in the read and write skills with a configured path. The analyst reads knowledge during research, and the orchestrator records lessons after the build and after `DIVERGENCE`. Skip these steps if the plugin is absent |
| E12 | Discipline profiles | High | M | Implement “All task types and agent-led setup” with profile packages for `data` (dbt, SQL, Airflow), `analytics` (notebooks and reports), `architecture` (ADR, C4), and `docs`. Include discovery indicators, default check commands, profile-specific rules, and a B1 counting rule based on each profile's product. Assemble `software` from the principles already described |
| E11 | Execution on the native engine | High | L | Implement “Execution on the native engine” with a `Depends:` field in `tasks.md`, workflow script generation for Claude Code, and a Hermes kanban adapter. Start with a spike on hooks inside workflows and the Hermes kanban API |
| E0 | Benchmark | High | M | Run 8-10 tasks with hidden tests across 2-3 repositories, including tasks for the `data`, `analytics`, and `architecture` profiles. Run `claude -p` with plain Claude Code, Superpowers, GSD Core, and ultra_flow (automatic approval for the run). Separately run with each principle enabled and disabled. Measure the hidden test pass rate, tokens and cost, time, scope violations, and number of questions asked of the human. Keep the task set identical. Move any principle that fails to improve metrics to the strict group or remove it |
| E7 | Multiple runtimes | Medium | L | Build twelve adapters for the fifteen agents in “Supported runtimes”. Run a live test of all three requirements for each agent. Start with the Qwen family (Qwen Code and GigaCode CLI), whose design is already documented in the project notes. ZCode and dsh remain conditional pending live testing |

### Supported runtimes

Selection on 2026-12-31 used three signals, GitHub stars, daily token rankings from [OpenRouter Apps](https://openrouter.ai/apps), and hook availability according to each agent's documentation. OpenRouter ranks only applications that route through OpenRouter and send attribution. Agents with their own backends (Cursor, Gemini CLI, Copilot, Antigravity) are therefore absent. Their absence reflects the channel and says nothing about popularity.

A runtime must meet all three requirements before an adapter is built.

1. A hook before a tool call must be able to block the call.
2. The artifact must be verifiable after a subagent returns, either through a post-tool hook or an explicit orchestrator step.
3. A user message hook must receive the text because approval by phrase in chat depends on it.

**The primary gate verifies the artifact independently of call interception.** Hooks inside subagents are unreliable almost everywhere. In OpenCode, `tool.execute.before` failed to fire for subagents (anomalyco/opencode#5894). In Crush, `PreToolUse` skips them. A report for Claude Code says `PreToolUse` and `PostToolUse` do not always fire for subagents. Primary verification therefore uses `git status`, the build, and JUnit XML after the builder returns. Intercepting individual calls provides additional protection. Only Claude Code has a field distinguishing human-typed text from injected text (`source`). Other runtimes cannot combine autonomous mode or a loop with approval by phrase in chat.

| # | Agent | Stars | Daily OpenRouter tokens | Hooks | Adapter family | Status |
|---|---|---|---|---|---|---|
| 1 | Claude Code | 161k | 1.9 trillion (#2) | All four, `source` field | Claude Code | Full support |
| 2 | ZCode (Z.ai) | 9k | 115 billion (#14) | Documentation matches Claude Code. Users report that only `SessionStart` and `UserPromptSubmit` fire reliably (zai-org/feedback#167 open) | Claude Code | Conditional on live testing of `PreToolUse` and `Stop` |
| 3 | OpenCode | 238k | Unranked | Plugins provide blocking `tool.execute.before` and `chat.message`. Subagent support is uncertain | Dedicated | Full support, artifact gate required |
| 4 | pi | 131k | 1.7 trillion (#3) | Extensions provide blocking `tool_call`, `tool_result`, `input` | pi | Full support |
| 5 | oh-my-pi | 42k | 453 billion (#9) | Same as pi, with subagent identification via `ctx.agent.kind` and worktree isolation | pi | Full support |
| 6 | Hermes Agent | 279k | 2.3 trillion (#1) | `pre_tool_call` can block calls. Message hook unconfirmed | Dedicated | Full support after message hook verification, kanban for E11 |
| 7 | Codex CLI | 141k | 607 billion (#6) | All four | Dedicated | Full support |
| 8 | DeepSeek Harness (dsh) | 303k | 474 billion (#7) | Only via bridge plugins (`dsh-hooks-claude-code`). Core support unconfirmed | Dedicated | Conditional on live testing of blocking, including in subagents. Native workflow engine for E11 |
| 9 | GitHub Copilot CLI | 12k | Unranked | All four, best subagent metadata (`agentId`, `parentAgentId`) | Dedicated | Full support |
| 10 | Gemini CLI | 110k | Unranked | All four, subagent calls indistinguishable | Dedicated | Full support |
| 11 | Cursor | Closed source | Unranked | All four, CLI has missed events | Dedicated | Full support, verify with `cursor-agent` |
| 12 | Antigravity CLI | Closed source | Unranked | All four, Agent Plugins | Dedicated | Full support |
| 13 | OpenHands | 97k | 133 billion (#13) | All four, `ASK` unimplemented | Dedicated | Full support |
| 14 | Qwen Code | 32k | Unranked | All four, 23 events | Qwen | Full support |
| 15 | GigaCode CLI | Qwen Code fork | Unranked | Same as Qwen Code, `tool_name` in Qwen format (`agent`, `write_file`) | Qwen | Full support |

Twelve adapters cover fifteen agents. Three pairs share adapters, namely Claude Code and ZCode, pi and oh-my-pi, and Qwen Code and GigaCode.

The second wave includes Cline (all hooks, 72k stars), Kilo Code (#4 by tokens, but missing both a message hook and a `Stop` hook), Factory Droid, and Goose.

Unsupported agents include Warp (no hooks), Crush (hooks cannot see subagents), Amp (no message hook, subagent calls indistinguishable), Kimi CLI and Roo Code (archived), Aider (no development since May 2026), and Strix (a penetration testing agent).

### Review of existing components

| Component | Decision |
|---|---|
| `change_gate.py`, `change_scope.py`, classes XS-L | Keep in the core and move to `uf` |
| `delta.html` via diagram-design | Keep for classes M and L |
| References and `context_router.py` | Move references into stack plugins. Keep `context_router` as the mechanism for the project and repo layers |
| Validators on every edit | Keep the dispatcher in the core and move linter packages into stack plugins |
| `pre_tool_use.py` | Keep as is with no further development. The sandbox provides the actual boundary |
| claude-hud in the README | Remove because it is unrelated to the workflow |

## Open questions

None. The next grooming step is to discuss the merits of the principles.
