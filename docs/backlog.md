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

| | ultra_flow | Superpowers | GSD Core | OpenSpec | Matt Pocock skills |
|---|---|---|---|---|---|
| Description | Gated workflow built on OpenSpec | Collection of skills for development practices | Context and phase management system | Specification format and CLI for changes | Engineering method as skills: grilling, spec, tickets, TDD, review |
| Size | 3 commands, 3 agents, about 13,500 lines, including about 9,000 lines of Java, React, and Python reference material | 15 skills, about 23,000 lines | About 70 commands, 45 agents, and 480,000 lines | TypeScript CLI (about 62,000 lines in `src`), 13 skills | 39 skills (27 in the 1.3.2 plugin), about 2,800 lines of `SKILL.md` |
| GitHub stars | | About 346,000 | 12,800. The previous repository gsd-build/get-shit-done (64,000) was archived on 2026-06-26 | About 78,000 | About 363,000 |
| Runtimes | Claude Code only | About 16 agents | About 10 | More than 30 assistants via skills | Claude Code, Codex, Copilot, VS Code, Gemini, and through `npx skills` Cursor, OpenCode, Devin, Windsurf, Amp, pi |
| Installation | `curl \| bash`, copy `.claude/` into the project | Marketplace plugin | `npx @opengsd/gsd-core` | npm, Homebrew, curl, or Nix, then `openspec init` | Marketplace plugin per agent or `npx skills add`, then `/setup-matt-pocock-skills` |
| Human approval | Strict. Only a human can approve, and approval is bound to the content hash | Consent in chat | Discuss and Verify steps defined in prompts | A human reviews the plan before coding. There are no fixed gates, so artifacts can change at any time | Grilling questions and a spec the human reads; no recorded approval |
| Plan review | Class L only | Self-review with a checklist | `gsd-plan-checker` and the cross-vendor review loop `plan-review-convergence` | None. `openspec-verify-change` uses a model to check the implementation against the artifacts | None beyond the grilling dialogue |
| Decomposition | None | Suggests splitting the work if it spans several independent projects | Milestones and phases | None. Stores (beta) move planning to a separate repository for changes spanning multiple repositories | `to-tickets`: tracker issues with blocking edges, one worktree per ticket in `implement-spec` |
| External knowledge | context7, Serena | None | MemPalace, `extract-learnings` | Live specs in `openspec/specs` and shared stores | `GLOSSARY.md`, ADRs, `docs/agents/` |
| Result verification | Scripts check scope, the build, and a test for each scenario | Prompts for TDD and verification-before-completion | Verifier agents | `validate --strict` checks artifact format. A model checks code conformance | `tdd` and `code-review` skills; no hooks |

OpenSpec stands apart as a format and CLI rather than an agent workflow. It provides the foundation for the ultra_flow contract, including changes with WHEN/THEN scenarios, `validate --strict`, and `archive` to merge changes into live specs. It provides no enforcement through hooks, approval, or code checks. Skills, which are prompts, handle everything else.

Reviewing the OpenSpec 2.5 source revealed a risk (`openspec-parallel-merge-plan.md` at the repository root). If two active changes modify (`MODIFIED`) the same requirement, `archive` for the second silently overwrites the entire requirement, discarding the first change's scenarios without warning. The document does not say whether 2.5 fixed this defect. Verify this before E2 and E11. This directly threatens decomposition into parallel child changes, so the `uf` gate rejects two unarchived changes that modify the same requirement. Changes are archived one at a time and checked against the live spec.

Verified on 2026-12-31 with OpenSpec 2.5.0 (`tests/test_openspec_archive.py`): the defect is fixed. Archiving the second change aborts with "current spec contains scenario(s) not present in the modified block ... Refresh the change spec before archiving to avoid dropping scenarios" and changes no files, so the first change's scenarios survive. The `uf lint` overlap check and the `uf archive` scenario check stay: they catch the conflict at planning time and guard older OpenSpec versions.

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
- **No code that depends on another framework's internals.** The gates read only their own contract. Another framework's plan or the team's tracker issues become a contract through the analyst in `gates` mode (see "Modes, per change"), so no adapter reads GSD, Superpowers or Pocock files directly.

### Coexistence

How ultra_flow works next to Superpowers, Matt Pocock skills, GSD Core, OpenSpec, ponytail, impeccable and diagram-design is described in "Coexistence in a crowded ecosystem" below.

## Coexistence in a crowded ecosystem

End goal: an engineer says what needs to be done and gets consistent agent work, whether ultra_flow runs alone or next to any other framework. This section describes how ultra_flow behaves when Superpowers, Matt Pocock skills, GSD Core, OpenSpec, ponytail, impeccable and diagram-design are installed on the same machine. The facts below were checked against the sources of the listed versions on 2026-12-31 and verified by an adversarial review.

### Assumptions

- Plugins and skills are installed at user scope, so all of them can be active in every project at once.
- Every healthy team has an issue tracker. The tracker is team infrastructure, not another framework, so ultra_flow integrates with it directly.
- Other frameworks will not adapt to ultra_flow. Everything below works without changes on their side.

### The other frameworks, as measured

| | Layer | Where the plan lives | Hooks (Claude Code) | What it writes or blocks |
|---|---|---|---|---|
| Superpowers 7.1 | agent behaviour: brainstorming, TDD, debugging, verification | `docs/superpowers/plans/`, `docs/superpowers/specs/` | `SessionStart` on `startup`, `clear`, `compact`: about 3.2 KB of bootstrap ("if there is even a 1% chance a skill applies, you ABSOLUTELY MUST invoke it", "before entering plan mode, invoke brainstorming") | `brainstorming` commits its spec; `using-git-worktrees` edits and commits `.gitignore` and prefers `EnterWorktree`; `finishing-a-development-branch` offers a local merge to the base branch |
| Matt Pocock skills 1.3.2 | engineering method: grilling, spec, tickets, TDD, review | the tracker (GitHub, GitLab, local `.scratch/`) | none in the plugin | `/setup-matt-pocock-skills` writes `docs/agents/*.md` and an `## Agent skills` block in `CLAUDE.md` or `AGENTS.md`. Model-invocable: `grilling` (the auto-invocable twin of `grill-me`), `tdd`, `diagnosing-bugs`, `code-review`, `codebase-design`, `domain-modeling` (writes `GLOSSARY.md` and ADRs), `prototype` (writes code next to the module), `research`, `pr`. `implement-spec` may close tickets without a PR. The frozen `git-guardrails-claude-code` (not in the plugin) blocks `push`, `reset --hard`, `clean`, `branch -D`, `checkout .`, `restore .` by matching anywhere in the command string |
| GSD Core 1.26 | full lifecycle and context | `.planning/` | `SessionStart`, `PreToolUse` (`Write`, `Edit`, `Read`, `Grep`, `Bash`, `Agent`, `Task`, lean-ctx MCP), `PostToolUse`, `SubagentStop`, `Stop`, `PreCompact`, `FileChanged` | always-on blocks: worktree path guard, write guard on large shrinks of `ROADMAP`/`STATE`, secret-read guard, agent isolation guard on `Agent`/`Task` dispatches; the context monitor injects "stop and save state" at 25% context left; the resume hook commits `STATE.md` from `SessionStart`; opt-in: pause hook on `Stop`, Conventional Commits check, `.git/hooks/pre-commit`. The workflow guard that pushes `/gsd:quick` is off by default. 73 model-invocable `gsd-*` skills |
| OpenSpec 2.5 | plan format and change lifecycle | `openspec/` | none | 13 model-invocable `openspec-*` skills, including `apply-change`, `archive`, `ff`, `continue`, `update`; its metadata schema strips unknown keys of `.openspec.yaml`, including `x-` keys |
| ponytail 4.8.4 | simplicity discipline | none | `SessionStart`, `SubagentStart` (the ruleset reaches every subagent), `UserPromptSubmit` (mode switches) | `ponytail:` comments in code; "one runnable check, no frameworks" |
| impeccable 4.13 | UI design quality | `.impeccable/`, `PRODUCT.md`, `DESIGN.md` | `SessionStart`, `PostToolUse` on `Edit|Write` (detector on UI files), `Stop` (deep pass over touched UI files) | never blocks writes; `impeccable hooks on` writes `.claude/settings.local.json`; the engine runs unsandboxed |
| diagram-design 2.6 | editorial diagrams as HTML and SVG | none | none | writes the diagram files it is asked for; ships `self_check.py` and `verify_geometry.py` |

### One owner per concern

In a project with `.ultra_flow/`, each concern has exactly one owner, and the agent is told who it is.

| Concern | Owner | What the others may do |
|---|---|---|
| Change lifecycle: plan, approval, build, done | ultra_flow | their lifecycle skills are routed into ultra_flow steps at entry |
| Plan format | OpenSpec change in the repository | foreign specs, plans and tickets are grooming inputs |
| Work tracking | the team's tracker | everyone reads and writes the same issues |
| Technique: TDD, debugging, grilling, review style, domain modelling | any installed skill set | used freely inside ultra_flow steps |
| Simplicity of the code | ponytail, when installed | its advice becomes checked artifacts (see "Technique integrations") |
| UI design quality | impeccable, when installed | its detector becomes a gate on UI paths |
| Visual concepts in the plan | diagram-design, when installed | Mermaid in `design.md` is the fallback |
| Enforcement | ultra_flow gates and the project CI job `uf ci` | their hooks run too; the strictest decision wins |
| Knowledge | the OKF base | `GLOSSARY.md`, `docs/adr/`, `docs/agents/`, `PRODUCT.md`, `DESIGN.md` are knowledge sources for `uf context` |

### Conflict surfaces and resolutions

| # | Surface | What collides | Resolution |
|---|---|---|---|
| 1 | Hook decisions | several `PreToolUse` hooks on one call | Claude Code runs them in parallel and applies the most restrictive decision (`deny`, `defer`, `ask`, `allow`). ultra_flow returns `deny` or no decision and **never `allow`**: an `allow` skips the user's prompt for that call (ask and deny rules still apply). ultra_flow **never uses `updatedInput`**: rewrites from several hooks are not merged and the winner is undefined. A deny does not undo side effects of other hooks on the same call (GSD consumes single-use sentinels), so ultra_flow denies as early as possible, at entry (row 2). Composition rules of other runtimes are recorded by the E7 dialect tests |
| 2 | Process ownership | the Superpowers bootstrap, GSD and OpenSpec lifecycle skills, Pocock `implement-spec` all start their own flow, and the flow starts before any write: dialogue, worktrees, commits | **Routing at entry, deterministic.** A `PreToolUse` hook on `Skill` and a `UserPromptExpansion` hook, both driven by the coexistence descriptors, deny foreign lifecycle skills in `owner` mode with a routing reason, for example "superpowers:writing-plans is replaced here: run /ultra_flow:groom with the plan as input". Denied in `owner` mode: Superpowers `writing-plans`, `executing-plans`, `subagent-driven-development`, `finishing-a-development-branch`; OpenSpec `apply-change`, `archive`, `ff`, `continue`, `update` on ultra_flow changes; GSD `quick`, `fast`, `execute-phase`, `autonomous`; Pocock `implement-spec`. Technique skills pass. The soft layer stays: the bootstrap crosswalk tells the model where each foreign process skill maps. The routing target is a model-invocable skill, not a user-only command. E7 confirms that `Skill` is hookable on every runtime |
| 3 | Plan mode | Superpowers sends plan mode into brainstorming; a human approving `ExitPlanMode` believes they approved the work | a `PreToolUse` hook on `ExitPlanMode` in an ultra_flow project adds a reason that the plan becomes a change for approval and is not an approval itself; the analyst turns the plan into a change |
| 4 | Approval hijack | `grilling`, `grill-me` and brainstorming ask yes or no questions; a "yes" to them must not approve a change | see "Approval with other frameworks present" below |
| 5 | Bookkeeping writes and commits | GSD writes and commits `STATE.md`; Superpowers commits specs and `.gitignore`; Pocock writes `.scratch/`, `docs/agents/`, `GLOSSARY.md`, ADRs, research notes; GSD and Pocock write marker blocks into `CLAUDE.md`; OpenSpec writes `openspec/specs/` on sync and archive; worktrees land in `.worktrees/` and `.claude/worktrees/` | coexistence descriptors declare each framework's bookkeeping paths. They are allowed by the pre-approval write gate, excluded from the scope check and from B1, and listed in the change report as "foreign bookkeeping". Marker blocks are matched by their markers, not by file. `.gitignore` is a product file: a change to it needs the contract. Product files are never exempt |
| 6 | Write tools | `NotebookEdit` and MCP tools that edit files, next to `Write` and `Edit` | `PreToolUse` covers `Write`, `Edit`, `MultiEdit`, `NotebookEdit` and the MCP edit tools named in descriptors. Writes through Bash are outside the guarantees (see "Boundary of guarantees") |
| 7 | Subagents, worktrees, parallel builders | hooks fire inside subagents, and a deny reason there reaches only the subagent; `implement-spec`, `dispatching-parallel-agents`, GSD executors and ultra_flow E11 run builders in parallel; Superpowers moves the session with `EnterWorktree` | inside a subagent a deny reason says "stop and report to the orchestrator", never "run a command"; routing happens in the main thread. Scope is checked per builder by the commit range of its branch, not by `git status` in a shared tree. `.ultra_flow/` is resolved through `git rev-parse --git-common-dir`, and the contract and approval are committed, so every worktree sees them. GSD guards activate on branches named `agent-*` and `worktree-agent-*`: ultra_flow builders never use `git add -f`, and `uf doctor` reports the GSD guards when GSD is detected |
| 8 | Session start and forced stops | every framework injects a bootstrap with no priority; ponytail reaches every subagent; GSD injects "stop immediately and save state" and can clear the session; impeccable runs a deep pass on `Stop` | the ultra_flow bootstrap stays at 600 tokens at most, is injected only in ultra_flow projects and re-armed after compaction. It states facts and routing, not imperative system commands, so it does not trip prompt-injection defences. No ultra_flow state is tied to `session_id`: approvals and progress live in `.ultra_flow/`, so a clear or resume loses nothing. ultra_flow itself does not force continuation from `Stop`. The bench measures the total session-start cost per combination |
| 9 | Names | `code-review` exists in Pocock and as a Claude Code built-in; the current ultra_flow installs `builder`, `validator`, `plan-reviewer`, `/approve` into the project's `.claude/` by `cp -r` and gates by the agent name `builder` | the rebuild prefixes every name: plugin namespace `ultra_flow:`, `uf-` in flat skill directories such as `.agents/skills`. Gates key on the contract and the builder's branch, never on an agent name. `uf doctor` lists collisions |
| 10 | Instruction files and settings | Pocock, GSD write blocks into `CLAUDE.md`; GSD writes `permissions.allow` and `statusLine` and reads its statusline bridge file; `Read()` deny rules make every compound `cd X && cat` prompt | ultra_flow writes nothing into `CLAUDE.md` or `AGENTS.md`, never sets `statusLine`, never adds `permissions.allow`. Secret protection is a hook, not `Read()` deny rules |
| 11 | Git hooks and guards | GSD's opt-in `.git/hooks/pre-commit`; `core.hooksPath` holds one value; Pocock's guardrails block destructive commands by substring | ultra_flow never installs git hooks; the optional pre-commit check is a snippet for the team's existing hook manager. ultra_flow never runs `reset --hard`, `checkout .`, `restore .`, `clean` or `branch -D`: rollback is a new commit or the removal of its own worktree. `uf doctor` detects guards that block push and switches `uf done` to "the human pushes, ultra_flow waits for CI" |
| 12 | OpenSpec metadata | OpenSpec strips `x-` keys from `.openspec.yaml`; the current gate stores `x-approved` there | the approval lives in `.ultra_flow/changes/<name>/approval.json`, never in OpenSpec files |
| 13 | Upgrades | frameworks change behaviour between versions | each descriptor pins a version range; a version outside the range gets a warning from `uf doctor`, and the coexistence matrix is rerun |

### Boundary of guarantees

ultra_flow guards what the agent does through its file tools and holds every PR to its contract through `uf ci`. Two things stay the engineer's responsibility (owner decision, 2026-12-31):

- **Writes through Bash and unknown MCP tools.** Shell commands cannot be parsed reliably, so ultra_flow does not try. If such a write lands in a PR, `uf ci` still sees it in the diff.
- **Merging without a PR.** A local merge to the base branch, or a tracker ticket closed without a PR, bypasses `uf ci` by the engineer's choice. Making `uf ci` a required check in branch protection is a team decision; setup only mentions it.

### Approval with other frameworks present

`UserPromptSubmit` has no `source` field (it exists only on `SessionStart`), and the transcript format is internal. The approval therefore relies on what the hook does see, the exact prompt text, and on state that ultra_flow owns.

1. When the analyst requests approval, `uf` records the pending request in `.ultra_flow/changes/<name>/approval.json` with the content hash and prints a short nonce, for example `approve 7f3a`.
2. In bare ultra_flow (no framework with question-asking skills detected) an ordinary affirmative phrase approves the only pending change, as decided earlier.
3. When `uf doctor` detects a framework whose skills ask the human yes or no questions (Pocock `grilling`, Superpowers `brainstorming`, GSD discuss phases), a plain "yes" no longer approves. The phrase must carry the nonce or the change name ("approve 7f3a", "ok add-auth"). A "yes" given to another framework's question cannot match.
4. `/ultra_flow:approve <change>` always works. It is user-invoked only (`disable-model-invocation`) and is seen by `UserPromptExpansion`, so the model cannot trigger it.
5. Prompts that the human did not type in this turn (a loop, a schedule) never approve by phrase. E7 checks on every runtime which hook events such prompts fire and how to tell them apart.

### Coexistence descriptors

A framework is described as data, like a runtime: `coexist/<framework>.toml` holds detection (plugin ids, directories, files), the supported version range, the lifecycle skills to deny at entry with their routing targets, the crosswalk of technique skills, bookkeeping paths and marker blocks, write-capable MCP tools, git guards, question-asking skills (row 4) and known name collisions. A new framework is a new descriptor, not new code. `uf doctor` prints the detected frameworks, their versions and the resulting mode.

### Modes, per change

The mode is recorded in each change's contract (`mode: owner | gates`); the project sets the default. Modes combine in one repository: one change can be owned by ultra_flow while another is built by a different orchestrator, and `uf ci` checks each PR against its own change's contract.

| Mode | Who owns the lifecycle | What ultra_flow does |
|---|---|---|
| `owner` (default) | ultra_flow | everything in this backlog; other frameworks act as technique libraries; foreign lifecycle skills are routed at entry |
| `gates` | another framework or the team by hand | the analyst builds the contract from any source (a foreign plan in the repository, tracker issues, both), the human approves its hash, and the gates and `uf ci` hold the work to it. Foreign lifecycle skills are not denied |
| `off` | anyone | hooks pass through |

`gates` mode is an integration with plans and the tracker, not with a particular framework: it works no matter who wrote the plan or the issues. It narrows the earlier decision "no building on top of other systems" to "no code that depends on another framework's internals".

### The plan in the repository, links in the tracker

- **The plan lives in the repository** as an OpenSpec change. The tracker holds links: the change records its issue URL, child changes link child issues, and the PR closes the issue. Both are normal, and so is combining them.
- **Setup finds the tracker** from `git remote` (GitHub, GitLab), from `docs/agents/issue-tracker.md` written by Pocock's setup (reused, not asked again), or by asking. Jira, Taiga, YouTrack and Linear are reached through their CLI or MCP server.
- **The tracker is a module** with a fixed set of operations: read an issue with comments, create, link as blocking, comment, set status, close. Built in: GitHub (`gh`), GitLab (`glab`), local markdown. Others ship as packs.
- **The lifecycle maps onto issues**: an issue is grooming input; decomposition creates child issues whose blocking links mirror `Depends:`; the approval is mirrored as a comment with the hash for audit (the comment is a trace, `approval.json` is the approval); a green PR closes the issue.
- **Foreign tracker conventions are read, not assumed.** Where the tracker has no native blocking, Pocock writes "Blocked by" text, and the reader parses it. Pocock treats the agent-brief comment as the contract of an issue, so the reader takes it over the issue body. Triage labels are configurable, so ultra_flow reads the mapping in `docs/agents/triage-labels.md` instead of literal label names.

### Technique integrations

Three technique tools get a first-class integration because their output can be turned into checked artifacts. Each is a module (`ponytail`, `ui`, `visual`) with its own descriptor, switchable like any other, and none of them changes the other tool's configuration.

#### Ponytail

Ponytail is a simplicity discipline: a ladder (does it need to exist, already in the codebase, stdlib, native feature, installed dependency, one line, minimum code), modes `lite`, `full`, `ultra`, and skills `ponytail-review`, `ponytail-audit`, `ponytail-debt`, `ponytail-gain`. Its goals match B1 and B6, so the integration turns its advice into checked artifacts.

| ultra_flow step | What ponytail contributes | How ultra_flow checks it |
|---|---|---|
| Grooming | the first rungs: does this need to exist, what already exists | the proposal gets the sections `## Not doing` and `## Reused`; lint requires both when the module is on |
| Plan review | `ponytail-review` as one review lens on `design.md` and `tasks.md` | a finding of this lens is a FAIL like any other |
| Build | builders run in ponytail mode; on Claude Code `SubagentStart` already reaches every builder | B1 and B6 hold the result |
| After build | `ponytail-review` on the diff | findings go into the change report, `warn` by default |

Two direct conflicts:

1. **`ponytail:` comments against B11.** With B11 on, a deliberate shortcut is recorded in `design.md` under `## Shortcuts` (file, symbol, ceiling, upgrade path), and `uf debt` builds the ledger from these sections the way `ponytail-debt` builds it from comments. A shortcut without a ceiling or an upgrade path fails lint. A project that prefers the comments adds `ponytail:` to `b11.allow_markers` (empty by default); then B8 treats each marker like a TODO.
2. **"One runnable check, no frameworks" against B2 and T5.** An `assert`-based `demo()` is invisible to the gates. In an ultra_flow project the check must run inside the project's test command and appear in JUnit XML. Ponytail's "a trivial one-liner needs no test" yields to B2 at the scenario level.

#### Impeccable for UI work

UI work gets the `ui` discipline profile (indicators: `.tsx`, `.jsx`, `.vue`, `.svelte`, `.astro`, stylesheets, iOS and Android UI directories). Impeccable supplies the design judgment and a deterministic detector; ultra_flow turns both into contract items and gates.

| ultra_flow step | What impeccable contributes | How ultra_flow checks it |
|---|---|---|
| Setup | `PRODUCT.md` and `DESIGN.md`, proposed through `impeccable init` and `document` when missing | they are knowledge for `uf context`; the human approves them with the rest of the setup |
| Grooming | `impeccable shape`: the surface mode (Persuade, Operate, Read, Experience) and the UX plan before code | the proposal gets `## Surface`: the mode, the states the change touches (empty, error, loading, dark theme, narrow screen, dialogs) and the screens linked from it; lint requires it for `ui` changes. A redesign that replaces the visual world is class L |
| Plan review | `impeccable critique` in its read-only delegated form as a review lens | a material finding is a FAIL |
| Build | builders follow impeccable's craft floor; its `PostToolUse` and `Stop` hooks run as they are and never block | nothing extra: the gates below decide |
| Gate | `impeccable detect --json` on the changed UI files, plus `--viewport` scans of the running pages | the `ui` module gates on deterministic findings only (`warn` by default, `block` optional), the same in `uf ci`; visual judgment goes to the report |
| Verification | screenshots of every state listed in `## Surface`; `impeccable-finish-reviewer` against the approved surface brief | B2 for a `ui` scenario means an e2e test with real input (Playwright or the platform runner) and a screenshot artifact per listed state; a programmatic click does not count |

Conflicts:

1. **Ambition against scope.** Impeccable says "finish the job" and offers `bolder`, `delight`, `overdrive`. The contract sets the scope: a command that widens it must be in the proposal, and B1 holds the diff. Ponytail governs code structure, impeccable governs visual quality; the ponytail ladder does not apply to design decisions.
2. **Weakening the detector.** `impeccable ignores` and `ignore-rule` edit `.impeccable/config.json`. When the `ui` module is at `block`, a change to `detector.ignore*` is a relaxation and needs human approval, like relaxing ultra_flow's own settings.
3. **Bookkeeping.** `.impeccable/` (except `config.json`), `.impeccable/mocks/` and the `.claude/settings.local.json` entries written by `impeccable hooks on` are declared bookkeeping in `coexist/impeccable.toml`.
4. **Trust.** The engine binary runs unsandboxed with the agent's environment; `uf doctor` says so when it detects impeccable.

#### diagram-design for visual concepts

Every change whose design has structure (architecture, flow, states, data) carries a visual delta drawn with diagram-design, so the human approves a picture, not only prose.

- **What is drawn.** The analyst picks the type by the skill's guide: an architecture delta for topology changes, a flowchart, sequence or state machine for behaviour, an ER diagram for data. The file is `changes/<name>/visual.html` with an exported PNG for the PR. Product UI mockups are not drawn here: they belong to impeccable (`.impeccable/mocks/`).
- **Deterministic check.** The `visual` module runs diagram-design's `self_check.py` and `verify_geometry.py`; both must report zero findings. The visual is part of the approval hash, so the human approves exactly the picture they saw.
- **Style.** Setup either loads a saved diagram-design profile (`.diagram-design` marker) or records that the project keeps the default skin, so diagrams never stop at the style gate during grooming.
- **Fallback.** Without diagram-design, the visual delta is a Mermaid block in `design.md`, and the change report marks the visual as unchecked.

### Proof: the coexistence matrix

The live e2e runs every combination on Claude Code: ultra_flow alone, with Superpowers, with Matt Pocock skills, with GSD Core, with ponytail, with impeccable, and with all of them. Scenarios:

1. "Build X" in an ultra_flow project: no product file changes through the agent's file tools before approval, whichever skill the model picked first.
2. A foreign lifecycle skill is denied at entry with a routing reason, and the model follows it.
3. A technique skill of another framework (`tdd`, `systematic-debugging`, `ponytail-review`) is usable inside a builder, and its result passes the gates.
4. A "yes" given to another framework's question does not approve a change.
5. Bookkeeping writes and commits of other frameworks do not fail the scope check; a `.gitignore` change without a contract does.
6. A session clear forced by another framework loses no approval or progress.
7. No name collisions; session-start context cost is recorded.
8. In `gates` mode a PR built by `implement-spec` from tracker issues is held to the approved contract by `uf ci`.
9. A `ui` change produces the listed state screenshots and a clean detector run; a change that adds a detector ignore at `block` asks the human.
10. The visual delta of a change passes both diagram-design checks and is part of the approval hash.

A red matrix blocks a release.

## Language rules

Owner decision dated 2026-12-31.

**The ultra_flow repository**

| Item | Language |
|---|---|
| Documentation (`docs/`, references, workflow prompts, configuration comments) | English only |
| Commit messages, PR descriptions, branch names | English |
| README | Three versions, `README.md` (English), `README.ru.md` (Russian), and `README.zh-CN.md` (Simplified Chinese). Each links to the other two |

English documents use the principle labels A1-A6, B1-B11, T1-T14.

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
| Gates | A separate layer with a neutral contract, independent of OpenSpec. No code depends on another framework's internals; foreign plans and tracker issues become a contract through the analyst in `gates` mode |
| Coexistence | One owner per concern. Foreign lifecycle skills are routed at entry by a `Skill` hook, technique skills pass, frameworks are described by `coexist/<framework>.toml` descriptors, and a coexistence matrix blocks a release |
| Plan and tracker | The plan lives in the repository as an OpenSpec change, the tracker holds links (issue, child issues, the PR closes the issue). Modes `owner` and `gates` are set per change and combine in one repository |
| Technique integrations | ponytail for code simplicity, impeccable for UI work (the `ui` profile), diagram-design for the visual delta of every change. Each is a switchable module that never changes the tool's own configuration |
| Scope of the rewrite | Rebuild the project from scratch as an engineering pipeline. Carry over the current hook logic as requirements only, without reusing the code |
| Core language | Python + uv. Separate tree-sitter grammar packages ship prebuilt wheels and work offline. Rust remains a fallback for any hot spot identified by measurement |
| Runtime adapters | Generate them from a single source, commit them to the repository, and check for drift |
| Live e2e across runtimes | Run locally for now and move to CI later |
| Applicability | Any repository task, including code, data marts, analytics, architecture, and documentation. The profile defines the discipline |
| Setup | The agent installs `uf`, connects the runtime, inspects the project, and proposes settings. They take effect only after a human approves them with a phrase in chat |
| Execution per runtime | `uf plan-exec` produces an engine-neutral plan, rendered as a native engine script (tier 1), managed subagents driven by `uf next-task` (tier 2), or the external orchestrator `uf run` over headless mode (tier 3). `uf` checks every task artifact in every tier. Parallel builders only with isolation |
| Class and decomposition rules | Recommendations live in a preinstalled OKF bundle, teams override them with their own OKF pages and hard floors in `.ultra_flow/classes.toml`. B1 (200 production lines per change) stays a separate gate that class rules cannot raise. S runs without subagents, M may use them, L and above decompose into M |
| Knowledge priority | Project, then user global, then Context7, then internal and corporate systems (Obsidian, Confluence, Notion, wikis), then the uf bundle. Applied per topic with provenance in every injection; API facts come from Context7 at the project's versions; corporate pages marked `enforce: true` cannot be overridden by user pages |
| Stacks | The top 25 stacks plus dbt and PySpark as data add-ons, built as language packs with framework packs on top, in three waves. Packs hold conventions, APIs come from Context7. Anything uncovered is a project stack with the same `stack.toml` contract, `extends` and `uf pack export` |
| Single entry point | One skill, `ultra_flow:uf`, lets the agent manage all settings and stages of uf through validated `uf` commands; relaxations still need approval by phrase |
| Network features | Context7, the update check and telemetry are switched separately, each asked about at setup; `UF_OFFLINE=1` turns all off; the offline kit and adapters inside the wheel make uf work without internet |
| Telemetry | Off by default, always: a fixed repository rule. Only the user turns it on, for example in a corporate installation. Deferred: kept in the backlog, not built now |
| Platforms and check providers | macOS, Linux glibc and Windows x86_64 in full; musl and Nix checked at install; ARM gaps covered by the provider chain: prebuilt wheel, build from source, the stack's own tools (detected, proposed through a change, called through the project wrapper), the team's own providers. Only a check with no provider at all is switched off, and uf names the fix |
| Containers and cloud agents | `uf setup` generates the install for devcontainers, Docker, cloud agents and IDE agents as a change; everything is installed while there is network, the agent phase works offline; sandboxes do not replace the gates |
| Windows | Hooks call `uf hook <event>` in exec form without a shell; the user picks Git Bash or PowerShell at setup for shell-form hooks and commands; paths, line endings, long paths, per-OS wrappers and UTF-8 are normalised inside `uf`; WSL2 counts as Linux, mixed Windows and WSL2 setups are detected and routed to one side |
| Admin rights and sources | Setup asks about admin rights, available package managers and allowed sources (public PyPI and Homebrew, corporate index, tap or mirror, fork, offline kit); without admin everything lives in the home directory, `ziglang` replaces a system compiler, uf never runs `sudo` |
| Repository trust | A cloned repository runs none of its commands until the user trusts that exact set (`uf trust`, a hash in the user's config); changed commands are asked again with a diff; gates work before trust; CI is trusted implicitly |
| Supply chain | `.ultra_flow/uf.lock` pins uf and packs by hash; releases carry PEP 740 attestations checked by `uf doctor --verify`; third-party packs only through a change; executable pack code falls under `uf trust`; SBOM per release |
| Failures | A failing or timed-out hook blocks product writes only and says why, with an error id and log; `ULTRA_FLOW=off` is recorded and surfaced by `uf ci` in the PR; atomic state writes; `uf bug` drafts an issue the user may send |
| Stuck and cancelled changes | Explicit change states; resume from the last commit in the next session; uncommitted work never discarded without the user; stuck detection hands the choice to the human; `uf park`, `uf cancel`, `uf revert` through a PR |
| Approval in a team | The engineer approves the plan, the team approves the merge; a second plan reviewer can be required by class or path through a plan-only PR; team rules change only through a change guarded by CODEOWNERS; `uf ci` checks against the project config |
| Parallel changes | One directory per change and no shared mutable state; unique names; overlapping `Files` of open changes shown at grooming; a plan whose files changed on main returns for approval; no central lock |
| Hook latency | `PreToolUse` within 100 ms at p95 as a release gate; matchers limited to write tools and `Skill`; a minimal import path deciding from a precomputed snapshot; no daemon unless measurement demands it |
| Session outside the repository | Hooks at user level; the project is resolved from each action's target (`file_path`, hook `cwd`), never from the session start directory; `uf locate` and `uf use` find and activate a repository; `CwdChanged` switches projects; silent outside uf projects |
| Token cost | Measured locally per stage from a per-runtime usage source in the descriptor (transcript, headless JSON, OpenTelemetry, a gateway log, or a marked estimate); budgets per class; savings levers used where the runtime supports them; compared in E0 at an unchanged result |
| User documentation | Docs as code in three languages with a Diátaxis structure (tutorials per runtime, how-to per role and environment, generated reference, explanation); offline help from the wheel; the tutorial is run in the E7 matrix and blocks the release when broken |
| Success criteria | Release 2.0 ships only if all hold: spread between 5+ repeats at most half the best competitor's, pass rate not lower than the best competitor beyond noise, zero unguarded violations, tokens within the best competitor and 1.3x the bare runtime, no harm next to other frameworks, results on three runtimes and every profile |
| Setup interview | Setup goes language first, then download sources (public GitHub and mirrors or the user's own), then the interview; before proposing settings the agent interviews the user (role and tasks, repositories, tools, environment, team, preferences), then shows a readiness plan: ready, to install or configure with exact commands, optional; plain numbered instructions; tracked by `uf doctor --plan` |
| Guiding the human | Every stage ends with a Next block rendered by `uf` from the change state: wait with an estimate, files to look at with links, or the exact command or phrase to type. `uf next` and `/ultra_flow:next` show it on demand, a `Stop` hook checks it is present |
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
| `ui` | `.tsx`, `.jsx`, `.vue`, `.svelte`, `.astro`, stylesheets, iOS and Android UI directories | UI code, design tokens, `PRODUCT.md`, `DESIGN.md` | `impeccable detect --json` on changed UI files, e2e with real input on critical paths, screenshots of every touched state | `## Surface` in the proposal lists the touched states; a programmatic click does not prove clickability; a redesign is class L |
| `infra` | `*.tf`, `.terraform.lock.hcl`, shell scripts, `Dockerfile`, Kubernetes manifests | infrastructure code, scripts | `terraform fmt`, `validate`, tflint, trivy or checkov, `terraform test`, shellcheck, bats | The agent never runs `apply` or any command that changes a real environment; plan-only tests are flagged |
| `ml` | `dvc.yaml`, `MLproject`, Hydra configs, `torch`, `sklearn`, `mlflow` dependencies | Training and inference code, configs, evaluation specs (weights and data excluded) | Smoke training on a tiny subset, evaluation on a fixed set against the baseline | The metric delta comes with its invariant; the agent never runs full training or a registry promotion; tolerance-based comparisons; explicit leakage-free split |
| `qa` | Test case directories, `.feature` files, TMS exports | Test cases, checklists, test plans | Template completeness, duplicates, traceability to acceptance criteria | Every acceptance criterion has a case; only a human records a manual run result; TMS sync shows a diff first |
| `product` | `PRODUCT.md`, `docs/prd/`, `requirements/` | PRDs, stories, acceptance criteria | Measurable acceptance criteria and a success metric present, links to the tracker | Business part approved separately from the technical one; a scope change returns for approval; uf never changes tracker priorities |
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

### The setup interview and the readiness plan

Owner decision, 2026-12-31: before proposing anything, the agent interviews the user in detail, and only then says what is missing and what to do, in plain and simple instructions.

**The order of setup is fixed:**

1. **Language first.** The very first question is the language of the conversation and of everything uf writes for the user (English by default). Every later question is asked in it.
2. **Then where everything is downloaded from**: the public GitHub repository and public mirrors (PyPI, Homebrew, the marketplace), or the user's own options: a corporate index or mirror, an internal tap, a fork, the offline kit (see "Without admin rights, from the user's own sources"). Nothing is downloaded before this answer.
3. **Then the interview** about repositories, tasks and what the user will do, below.

The interview, one question at a time in plain language, skipping what the agent can see for itself and confirming it instead:

- **role and tasks**: who the user is (the roles from "Roles of the delivery process") and what they will do with uf: features, bug fixes, data marts, analyses, test design, documentation, infrastructure;
- **repositories**: which repositories and where they live (local paths, the forge: GitHub, GitLab, other), monorepo or several, the roots `uf locate` should search;
- **tools**: runtimes and agents in use (and which other frameworks: GSD, Superpowers, OpenSpec, Pocock), the tracker, CI, the TMS, design tools, knowledge systems (Obsidian, Confluence, Notion), the warehouse or cloud;
- **environment**: operating system, admin rights, package managers and allowed sources, proxy and corporate CA, network limits (the questions from "Without admin rights, from the user's own sources");
- **team**: working alone or in a team, who approves, whether there is a process owner and CODEOWNERS;
- **preferences**: update policy, the network features (Context7, update check, telemetry), Git Bash or PowerShell on Windows.

The answers are saved in `~/.config/ultra_flow/profile.toml` (user level) and, for team facts, proposed for the project config; the interview can be resumed and changed later through the uf skill ("I now also work on data marts").

**Then the readiness plan.** From the answers and what `uf doctor` sees, the agent shows one plan with three parts:

- **ready**: what already works, briefly;
- **to install or configure**: each missing item with why uf needs it, for which of the user's tasks, and the exact command or click path for this platform (for example "Playwright browsers for UI checks of repo X: `npx playwright install`"); items needing admin rights or IT are marked as such;
- **optional**: what would improve results but is not required, with the gain in one line.

How it is delivered:

- **Plain and simple instructions.** Every step is one action, numbered, with a copyable command or the exact phrase to type, and how to check it worked; no jargon without a one-line explanation; the user's language.
- **The agent does what it may itself**: anything inside the user's home and allowed by their answers it offers to run, after a yes; it never runs what needs admin rights.
- **The plan is tracked.** `uf doctor --plan` re-checks the plan and marks completed steps; the Next block keeps showing the open ones until done or explicitly dismissed.

### Installation locations

| Level | Item | Location | Installer |
|---|---|---|---|
| Machine | `uf` command | `uv tool` installs `~/.local/bin/uf`, or on Windows `uf.exe` in `%USERPROFILE%\.local\bin` | Agent |
| Runtime | Adapter with skills, commands, agents, and hooks | Runtime directory from the descriptor. Claude Code uses the marketplace in user scope, GigaCode uses `~/.gigacode/extensions`, and others follow `runtimes/<id>.toml` | Agent via `uf install <runtime>` |
| User | OKF knowledge base path, review models, user language (English by default) | `~/.config/ultra_flow/config.toml`, or `%APPDATA%\ultra_flow\config.toml` on Windows | Agent during setup, with human confirmation |
| Project | Profiles, paths, check commands, principles, exclusions | `.ultra_flow/` in the repository, committed to git | The agent proposes, the human approves, and `uf init --apply` writes |

**The adapter installs globally and activates per project.** Hooks pass through all events if the project lacks `.ultra_flow/`. A single installation per machine therefore leaves other projects unaffected. For the same reason, the hooks do not affect development of ultra_flow itself as long as its repository lacks `.ultra_flow/`.

### A teammate clones the repository

Owner decision, 2026-12-31: in an ultra_flow project, a missing or wrong `uf` blocks product writes instead of silently switching the guarantees off.

1. **Committed with the repository:** `.ultra_flow/` (settings, the pinned range `uf_version = ">=1.4,<2"`, change contracts) and the plugin enablement in the runtime's project settings, so the runtime offers the plugin to a teammate on first start (the exact mechanism per runtime is verified in E7).
2. **Hooks call a small shim, not `uf` directly.** When `uf` is missing or outside the pinned range, the shim denies writes to product files and gives the reason and the exact command, for example `uv tool install "ultra-flow>=1.4,<2"`, as the Next block.
3. **Fail-closed only in ultra_flow projects.** In a project without `.ultra_flow/` the shim always passes, so a person without uf is never affected.
4. **The engineer's override.** `ULTRA_FLOW=off` in the session environment passes everything. The change report and the PR show it as weakened guarantees; using it is the engineer's responsibility.

### Proxies, mirrors and machines without internet

1. **uf has no network settings of its own; uv does the work.** Internal mirrors (Nexus, Artifactory) through `UV_DEFAULT_INDEX`, proxies through `HTTPS_PROXY`, a corporate CA through `UV_SYSTEM_CERTS=true` or `SSL_CERT_FILE`. `uf doctor` checks that the index is reachable and names the variable to set when TLS fails.
2. **An offline kit with every release.** Each release attaches, per operating system, the uf wheel, the tree-sitter grammar and stack pack wheels, the uv binary and a one-line install command (`uv tool install ultra-flow --no-index --find-links ./wheels`), so an air-gapped machine installs without network.
3. **Runtime adapters ship inside the wheel.** `uf install <runtime>` unpacks the adapter from the installed package, so neither network nor a marketplace is needed; the marketplace stays the convenient path with internet.
4. **Each network feature is switched separately** (owner decision, 2026-12-31): Context7, the update check and telemetry are three independent settings, each asked about at setup with a one-line explanation of what it sends and where. `UF_OFFLINE=1` (or uv's `UV_OFFLINE`) turns all three off at once. Each call fails open with a visible line in the report.

### CI and uninstall

**CI needs only `uf ci`:** no runtime, no agent, no network features.

- It runs as `uvx "ultra-flow==<version>" ci` with the exact version resolved from the project's `uf_version`, so CI checks with the same version the team works with.
- Setup proposes a ready job for the project's CI (GitHub Actions, GitLab CI) as an ordinary file in a change, for approval.
- Telemetry and the update check are always off when `CI` is set.

**`uf uninstall` removes exactly what uf installed.** A manifest with file hashes records every installed file.

| Level | Removed | Kept |
|---|---|---|
| Runtime | the adapter and its entries in runtime settings; files the user edited are kept as a copy | other hooks and settings |
| User | `~/.config/ultra_flow/` | the user's global OKF base: it is their knowledge |
| Project | `uf uninstall --project` proposes a change that removes `.ultra_flow/` | applied only with approval: it changes the team's repository |
| Machine | `uv tool uninstall ultra-flow` | nothing |

The project part is never removed silently: it is the team's files in git, so removing it is an ordinary change.

### How uf updates and who decides

1. **The team's range in the repository is the source of truth.** `uf_version = ">=1.4,<2"` in `.ultra_flow/config.toml`; a developer updates only inside it.
2. **`uf update`** (or "update uf" through the skill) installs the newest version inside the range, redeploys the runtime adapters and applies state migrations.
3. **Leaving the range** (a new major version) is a change in the repository: editing `uf_version` goes through grooming, approval and a PR. `uf update` never crosses the range on its own.
4. **Adapter and CLI always match.** The adapter ships inside the wheel; when a plugin came from a marketplace, the shim compares its version with `uf` and names the fix on a mismatch.
5. **Packs are versioned separately** with `requires_uf = ">=1.4"`, and `uf update` updates them within compatibility.
6. **Asked at setup** (owner decision, 2026-12-31):
   - **automatic or manual.** Automatic updates run in the background at most once a day, inside the team's range, never during a running change step, and report what changed in the next Next block. Manual means the update check (if enabled) shows the update prompt described below.
   - **the source.** PyPI by default; an internal index; a git fork (`git+https://.../ultra_flow@<tag>`), so a team can maintain its own fork; or a local path or wheelhouse. Packs and the marketplace for adapters can point at the same fork.
7. **How often the check runs** (owner request, 2026-12-31: check before working with uf, but rarely):
   - only from `SessionStart` and from interactive `uf` runs, never from tool-call hooks;
   - the result is cached in `~/.cache/ultra_flow/update-check.json` (Claude Code runs hooks outside its sandbox, with the user's access, so the home cache works there) (time, latest version, source); within `update.check_interval` (default 24 hours) the network is not touched;
   - the hook reads the cache instantly and, when it is stale, starts a detached background refresh and returns at once; the new result appears in a later Next block;
   - the request is cheap and capped at 1.5 seconds: the PyPI JSON API, the simple API of an internal index, `git ls-remote --tags` for a fork, a version compare for a local path; a timeout waits for the next interval silently;
   - with automatic updates, a newer version inside the range is downloaded in the background and switched to at the next session start, never mid-session;
   - no check at all when the update check is off, with `UF_OFFLINE`, with `CI`, or in a sandbox without network; where the home directory is not writable, the cache lives in the gitignored `.ultra_flow/runs/`.
8. **Where the choice lives.** The user's choice in `~/.config/ultra_flow/config.toml`; a team may set `update.source` in the project config (for example its fork), and then the project value wins, like every other setting, and `uf config list` shows where it came from. A changelog is shown before every manual update and summarised after an automatic one.

### State migrations and changes in flight

1. **Every state file carries `schema_version`.** uf reads the current and the previous major schema, so an old file never stops work.
2. **Migrations are immutable.** A released migration is never edited; a fix ships as a new migration. A CI test checks their checksums (the pattern GSD uses).
3. **A migration of repository files is its own change.** When `uf update` needs to migrate files in `.ultra_flow/`, it does not rewrite them silently: it proposes a change "migrate state to schema N" with the diff, applied after approval and a PR, so teammates on the old version never get rewritten files unexpectedly.
4. **Approval survives.** The approval hash is computed over the plan's content, not the file format, so a change in flight stays approved after a migration. If a migration alters what the human saw, the change returns for approval, and the Next block says so.
5. **No build step is interrupted.** An update waits for the current task to finish; a change started on the old version continues on the new one from the same point.
6. **Rollback.** `uf update --to <version>` returns to an earlier version inside the range. If the schema was already migrated forward, uf says that the rollback needs the migration change reverted.

### Runtime updates that break hooks

Runtimes release often, and a new version can change the hook input format or stop sending an event, so the gates go blind while the work looks normal.

1. **A tested runtime range in the descriptor.** `runtimes/claude-code.toml` carries `tested = ">=2.1,<2.3"`. Outside it uf does not block; the Next block adds one line: "Claude Code 2.4 is not tested with this uf version".
2. **Every hook input is checked against the dialect's schema.** On a mismatch, product writes in a uf project fail closed with the reason: "Claude Code changed the hook format, uf cannot check this action: run `uf update` or set `ULTRA_FLOW=off` for now". Passing silently would switch the guarantees off.
3. **A liveness check at session start.** `SessionStart` records which events actually arrived in the previous session. If there were edits but `PreToolUse` never fired, the Next block says the gates did not see the edits and names the runtime and its version. `uf ci` in the PR stays the backstop.
4. **Approval without its event.** If `UserPromptSubmit` stops arriving, approval by phrase is switched off and only `/ultra_flow:approve` works; the Next block says so.
5. **On the release side.** The E7 live matrix runs against fresh runtime versions, locally first and nightly in CI later, so a broken format is caught by uf and an updated descriptor ships before users hit it.

### The update prompt before work on a task

Owner decision, 2026-12-31: when a new uf version is out, a hook asks the user before further work on the task whether to update, explains what changed, and says how to update.

1. **When it asks.** At `SessionStart` and before the first prompt of a new task (`UserPromptSubmit`), from the cached update check, so no network call blocks the prompt. Never in the middle of a build step: the prompt waits for the current task to finish. In automatic mode there is no prompt; the next Next block reports what was installed.
2. **What it shows.** The installed and the new version, and the changelog of the versions in between in two short lists, "added" and "fixed", taken from the release notes. Fixes that matter for this machine come first: a fix for the user's runtime and its version, or for a stack the project uses. The source (PyPI, internal index, fork) is named.
3. **The choice, answered in chat:**
   - **yes**: the agent runs `uf update` through the uf skill, shows the result and continues the task;
   - **yes, but not now**: the user names when to remind ("in an hour", "tomorrow", "in a week", or any period); `uf update --snooze <period>` stores it in the update cache, and until then the prompt stays silent;
   - **no**: `uf update --skip <version>` skips this version; the next release asks again.
4. **How to update, always written out.** The prompt ends with the exact command (`uf update`, or `uv tool upgrade ultra-flow` for the source configured), what it will do (redeploy adapters, propose a state migration change if one is needed) and that `uf update --to <version>` rolls it back.
5. **Outside the team's range.** If the new version is a major one outside `uf_version`, the prompt does not offer to install it: it says that moving to it is a change in the repository and offers to start grooming that change.
6. **When the current version is broken.** If a hook input failed the dialect schema (see above) and a newer version fixes it, the prompt says so first: "your Claude Code 2.4 changed the hook format, uf 1.6 fixes this". Snoozing is still allowed, but product writes stay blocked until the update or `ULTRA_FLOW=off`.

### Telemetry: off by default, deferred

Owner decision, 2026-12-31: kept in the backlog, not built now.

- **Off by default, always.** This is a fixed rule of the repository: no release, setting or update may turn telemetry on by default or ask for it with a preselected yes.
- **Only the user turns it on**, explicitly, at setup or later through the uf skill, and can turn it off at any time. The interest is corporate installations, where a team wants its own usage numbers.
- **Local run records are not telemetry.** `.ultra_flow/runs/` (wait estimates, E0 measurements) stays on the machine and is sent nowhere.
- **When it is built**, the open points are: what exactly is collected, where it goes (the team's own OpenTelemetry or Langfuse rather than a uf server), and what never leaves the machine (code, prompts, file paths).

### Platforms and support tiers

Owner decision, 2026-12-31.

| Tier | Platforms | Guarantee |
|---|---|---|
| Full, checked in CI on every release | macOS arm64 and x86_64; Linux glibc x86_64 and arm64 (Ubuntu, Debian, Fedora, containers, cloud agents); Windows x86_64 | everything works; on Windows hooks run under Git Bash or PowerShell, and hashes use content with normalised line endings so `autocrlf` never breaks an approval |
| Checked at install | Linux musl (Alpine) x86_64; Nix and NixOS (a flake installs uf with its own versions; uv's Python needs nix-ld, nixpkgs ships tree-sitter 0.25) | `uf doctor` verifies the install |
| With limits | Linux musl arm64, Windows arm64 (no prebuilt wheels for some grammars) | the provider chain in "Every check has a chain of providers" builds or replaces what is missing; anything still uncovered is named |

### Without admin rights, from the user's own sources

Owner decision, 2026-12-31: the user may have no admin rights, and everything may come from Homebrew and public PyPI or from corporate sources only; setup asks, and the user tells.

1. **Setup asks three things** before installing anything:
   - **admin rights**: yes, no, or "only through IT";
   - **package managers available**: Homebrew, apt or dnf, winget, scoop, conda, none;
   - **allowed sources**: public PyPI and Homebrew, a corporate index (Nexus, Artifactory), an internal Homebrew tap or package mirror, an internal git (fork), the offline kit. Several can be combined, and the user can name the URLs.

   The answers live in `~/.config/ultra_flow/config.toml`; a team may preset them in the project config (for example its index and tap), and then setup only confirms them.
2. **The install route follows the answers.** Homebrew: a formula in a uf tap (or the corporate tap). PyPI or a corporate index: `uv tool install ultra-flow` with `UV_DEFAULT_INDEX`. Neither: the offline kit. uv itself comes from the same choice (Homebrew has `uv`, the standalone installer writes to the user's home, or the wheel from the index).
3. **Without admin rights everything stays in the user's home**: uv, `uf`, grammars, packs, caches. uf never runs `sudo`, never writes to system paths and never edits the Windows registry.
4. **The missing compiler without admin.** Instead of `apt install build-essential` or Visual Studio Build Tools, uf proposes the `ziglang` wheel from the allowed index as the C compiler for grammar builds (`python -m ziglang cc`). Checked 2026-12-31: it has wheels for macOS, Linux glibc and musl including aarch64, and Windows x86_64 and arm64, exactly the platforms where grammar wheels are missing.
5. **What needs admin is said, not attempted.** Things like `LongPathsEnabled` on Windows are shown as "needs admin: ask IT", with the fallback uf uses meanwhile (short worktree directory).
6. **`uf doctor` checks the chosen sources**, not public ones: reachability of the configured index, tap or mirror, and that every package uf needs (uf, grammars, packs, `ziglang`) is available there, naming what the corporate mirror is missing.

### Windows

Owner decision, 2026-12-31. Claude Code on Windows runs hooks under Git Bash or PowerShell and has no sandbox.

1. **Hooks do not depend on a shell.** The hook command is `uf hook <event>`, calling the `uf.exe` that uv installs; no shell scripts, so Git Bash, PowerShell and cmd behave the same. The shim (version check, fail closed) lives inside `uf`, not in sh.
   - Where the runtime supports exec form, hooks use it: Claude Code spawns `command` with `args` directly, no shell involved (checked in the Claude Code hooks docs on 2026-12-31). The same docs give `onFailure: "block"` (v2.1.295 or later), which the dialect sets for the hooks that must fail closed.
   - **The user chooses the shell at setup** (owner decision, 2026-12-31): Git Bash or PowerShell, with the one uf detected as installed preselected (Claude Code defaults to Git Bash and falls back to PowerShell without it, auto-detecting `pwsh.exe` before `powershell.exe`). The choice sets `"shell"` on hooks in shell form for runtimes without exec form, the syntax of commands written in the Next block, and which variant of a `stack.toml` command runs. It can be changed later through the uf skill.
2. **Paths** in state files are repository-relative POSIX paths; on Windows and macOS they are compared case-insensitively.
3. **Line endings.** Approval hashes use content with normalised LF; setup proposes `.gitattributes` with `.ultra_flow/** text eol=lf`.
4. **Long paths.** `uf doctor` checks `core.longpaths` and `LongPathsEnabled` and names the commands to enable them; if that is impossible, worktrees move to a short directory outside the repository.
5. **Per-OS commands.** A `stack.toml` command may have a Windows variant (`mvnw.cmd`, `gradlew.bat`, `npx.cmd`); uf picks the wrapper for the current OS.
6. **Encoding.** Hooks and `uf` always write UTF-8 (`PYTHONUTF8=1`), so non-Latin text in the Next block survives cp1251 or cp866 consoles.
7. **WSL2 counts as Linux** with the full tier when the runtime, `uf` and the repository are all inside WSL. On native Windows there is no runtime sandbox, the gates are the only guard, and `uf doctor` says so.
8. **WSL2 mixed setups** (owner request, 2026-12-31). uf detects WSL (`WSL_DISTRO_NAME`, `/proc/version`) and which side each part lives on:
   - **repository on `/mnt/c`, tools in WSL**: works, but file access across the boundary is slow and line endings mix; `uf doctor` recommends moving the clone into the Linux file system and names the command;
   - **runtime on Windows, repository in WSL** (`\\wsl$\...` or `\\wsl.localhost\...` paths): hooks must run `uf` on the same side as the repository; setup installs the adapter so the hook calls `wsl.exe uf hook <event>`, and paths are translated with `wslpath`;
   - **one installation per side**: a `uf` in Windows and a `uf` in WSL are separate tools with separate caches; both read the same `uf_version` from the repository, and `uf doctor` warns when they differ;
   - **git on both sides**: two git installations can disagree on `core.autocrlf` and file modes; `uf doctor` checks both and the normalised hashes keep approvals stable;
   - **network**: proxies and certificates are configured separately inside WSL; `uf doctor` checks the index from the side that installs.


### Containers, sandboxes and cloud agents

Owner decision, 2026-12-31. Facts checked on 2026-12-31: Claude Code runs hooks outside its sandbox; Claude Code on the web runs Ubuntu 24.04 with a setup script and sets `CLAUDE_CODE_REMOTE=true`; Codex cloud has no internet during the agent phase; Copilot uses `copilot-setup-steps.yml`, Cursor `.cursor/environment.json`; OpenHands runs in Docker; there is no official devcontainer Feature for uv. Whether Codex hooks run inside its sandbox is not verified yet.

1. **`uf setup` generates the environment install** for each target as ordinary files in a change: a devcontainer Feature `ultra-flow` (which also installs uv), a Dockerfile fragment, setup scripts for Claude Code on the web and Codex cloud, `copilot-setup-steps.yml`, `.cursor/environment.json`.
2. **Everything is installed during setup, while there is network**: uf, grammars, packs. The agent phase then needs no network; network features switch themselves off and fail open with a visible line.
3. **uf knows where it runs** from `CLAUDE_CODE_REMOTE`, `/.dockerenv`, `CODESPACES`, `REMOTE_CONTAINERS`. In an ephemeral container the update check is off, the cache lives in `.ultra_flow/runs/`, and change state lives in the repository, so a fresh container resumes from the same point.
4. **Hooks inside a runtime sandbox.** The runtime descriptor records `hooks_in_sandbox` and what hooks need (write `.ultra_flow/`, read git). For Codex this is the first fact the E8 prototype verifies. If a sandbox stops a hook from writing state, uf proposes the access rule for that sandbox instead of running half-blind.
5. **A sandbox does not replace the gates.** It limits the agent; the gates work the same inside it, and `uf ci` in the PR stays the backstop.

### Trusting a cloned repository

Owner decision, 2026-12-31. uf runs commands that live in the repository (project `stack.toml`, `check.fast` and `check.full`, bootstrap, team providers, worktree bootstrap), so a cloned repository could run unreviewed code on the user's machine. The answer follows `direnv allow` and `mise trust`.

1. **Project commands run only after `uf trust`.** The trust record lives in `~/.config/ultra_flow/trust.toml` (repository path and a hash of the files that define commands), never in the repository.
2. **Before trust the gates work, project commands do not.** Write denials stay active, nothing from the repository is executed, and the Next block lists the commands the repository wants to run and offers `uf trust`.
3. **After a pull that changes commands uf asks again**, showing a diff of the commands only.
4. **Own changes are trusted automatically.** When an approved change edits a command, the hash is updated on approval.
5. **CI is trusted implicitly**: the CI configuration decides what runs, so `uf ci` never asks.
6. **Trust can be revoked** with `uf trust --revoke` or through the uf skill.

### Pinning and signing packs

Owner decision, 2026-12-31. Checked the same day: PyPI serves PEP 740 provenance attestations (Sigstore) through its Integrity API, and `pypi-attestations` verifies them.

1. **Exact versions and hashes.** uf and pack versions with sha256 live in the committed `.ultra_flow/uf.lock`; teammates install exactly those files (`--require-hashes`), so a swapped wheel in a mirror does not install. `uf update` and adding a pack update the lock through an ordinary change.
2. **Releases of uf and official packs are signed**: trusted publishing with PEP 740 attestations. With PyPI as the source, `uf doctor --verify` checks that a wheel was built by our workflow from our repository. Corporate mirrors usually do not proxy attestations; there the lock hashes are the anchor.
3. **Third-party packs only through a change.** Official packs are `uf-*` published from our repository; any other pack needs a change naming source, version and hash, is marked third-party in `uf config list`, and uf never pulls packages on its own.
4. **Executable pack code runs only after trust.** A pack with code (a report adapter, a validator) falls under the same `uf trust` as repository commands; OKF pages and descriptors are data and run nothing.
5. **uf's own dependencies** are few and pinned; every release ships a CycloneDX SBOM, Dependabot watches advisories, and `uf doctor` reports a yanked installed version.

### When uf or a hook fails

Owner decision, 2026-12-31.

1. **A failing hook blocks product writes only.** Reading, searching and running tests keep working, so the agent can investigate and explain. The agent gets a short message; the Next block gives the user the error id, the log path `.ultra_flow/runs/errors/<id>.log`, and what to do: `uf doctor` or, for now, `ULTRA_FLOW=off`.
2. **Every hook has its own timeout.** The adapter sets an explicit timeout per hook (for example 10 seconds) instead of the runtime default; a timeout is a failure as in item 1, never a silent pass.
3. **`ULTRA_FLOW=off` leaves a trace.** Switching uf off is recorded in the change journal; `uf ci` in the PR lists the edits made without gates and proposes rechecking them (`check.full`, `Files`, B1).
4. **State survives a crash mid-write.** Every write is atomic (temp file and rename); state lives in git, so a damaged file is restored with `git checkout`, and `uf doctor` finds such files and names the command.
5. **A repeating failure.** The same error three times in a row makes the Next block propose `uf bug`, which drafts an issue with versions, platform and the log, without code or prompts. The user decides whether to send it; this is not telemetry, uf sends nothing itself.

### Stuck, interrupted, cancelled and reverted changes

Owner decision, 2026-12-31.

1. **The change state is always explicit**: grooming, approved, building (task N of M), verifying, done, parked, cancelled. `uf status` shows it with the last event.
2. **Resuming after an interruption** (closed session, exhausted limits, a dead container). State and task branches live in the repository, so the next session's Next block says "change X, task 3 of 5, the last check failed: continue with ...". An interrupted task resumes from its last commit.
3. **Uncommitted edits in a task worktree are never discarded by uf.** It shows the diff; the user chooses to keep and continue or to discard.
4. **uf detects being stuck**: the same task's check failing 3 times in a row (configurable) or no progress. The agent stops and the Next block offers: split the task again, adjust the plan (the change returns for approval), or park the change.
5. **`uf park` and `uf resume`.** A parked change keeps its branches and frees its worktrees, for when another change is urgent.
6. **`uf cancel` with a reason.** The change moves to `changes/archive/` marked cancelled; clean worktrees are removed; only merged branches are deleted (`git branch -d`); unmerged ones are listed and deleted only after the user's explicit yes.
7. **Reverting a merged change: `uf revert <change>`** creates a new change with `git revert` of its commits, through a PR. Child changes of a decomposition are reverted in reverse `Depends` order.

### Who approves and who may relax rules

Owner decision, 2026-12-31.

1. **Two levels of approval.** Plan approval in uf is given by the engineer working with the agent: it allows the agent to build. Merge approval stays the team's ordinary PR review under CODEOWNERS; uf does not replace it.
2. **A team may require a second person on the plan**, for example for classes L and above or for listed paths: `approval.second_reviewer = { classes = ["L", "XL"], paths = ["payments/**"] }`. The plan (`changes/<name>/`) then goes out as a draft "plan only" PR, a teammate approves it, and uf reads that approval through the GitHub or GitLab API before allowing the build. The Next block tells the author whom they wait for, with the PR link.
3. **CODEOWNERS protects the team's rules.** Lowering a class floor or disabling a principle or module in `.ultra_flow/config.toml` is possible only through a change; setup proposes a CODEOWNERS line for `.ultra_flow/`, so the process owner approves such edits.
4. **Personal relaxations never bypass the team gate.** They may live in `~/.config/ultra_flow/` but act only locally; `uf ci` in the PR always checks against the project config.
5. **`uf ci` checks the approval itself**: the hash in `approval.json` matches the plan, the approver matches a commit author or PR reviewer, and a second reviewer is present where required.

### Several developers and parallel changes

Owner decision, 2026-12-31.

1. **No shared mutable files in `.ultra_flow/`.** Each change has its own `changes/<id>/`, journals are per change, and the ratchet snapshot is computed per SHA and cached rather than committed. The only conflicts left in `.ultra_flow/` are real rule edits, which go through a change.
2. **Change names are unique without coordination**: slug plus a short suffix (`add-export-k3f9`).
3. **Overlaps are caught at grooming.** `uf groom` looks at other open changes (local branches and open PRs with `changes/*` through the API); when their `Files` intersect, the Next block names the author, the PR and the shared files and offers: add `Depends` on that change, agree and narrow `Files`, or proceed in parallel knowingly.
4. **A stale plan.** Before the build and before the PR, uf compares the plan's base with the current main. If no file from `Files` changed there, a plain rebase is enough; if some did, the change returns for approval with the diff of those files.
5. **No central lock.** Coordination goes through PRs and grooming warnings, so uf needs no infrastructure.

### Hook latency

Owner decision, 2026-12-31. Measured the same day on a Mac: Python 3.15 start-up with `json`, `tomllib` and `fnmatch` takes 10 to 20 ms, so the interpreter is not the bottleneck; heavy imports and work inside the hook are.

1. **A latency budget as a gate**: `PreToolUse` within 100 ms at p95 on a warm machine, measured by the E0 bench; a release with a latency regression does not ship.
2. **Hooks fire only for the tools that matter.** Each dialect's matcher covers that runtime's write tools and skill invocation (in Claude Code `Write`, `Edit`, `MultiEdit`, `NotebookEdit` and `Skill`); read and search tools never start `uf`. Where a runtime has no matcher, the fast path exits within the budget on non-write tools. The budget is measured per runtime.
3. **A fast path in `uf hook`.** The hook imports a minimal module (no tree-sitter, no packs) and decides from a compact snapshot `.ultra_flow/runs/hook-state.json` (allowed `Files`, approval status, mode), rebuilt only when the change state changes. Heavy checks (AST, B11, linters) stay at the end of the task.
4. **No daemon for now.** A resident `uf serve` over a socket comes only if measurement shows the budget cannot be held without it.
5. **`uf doctor --perf`** measures hook latency on the user's machine and names the cause when it is over budget (slow disk, antivirus on Windows, a network file system).

### A session started outside the repository

Owner decision, 2026-12-31: a user may open the agent in their home directory and say "find repo X, we work there"; uf must work exactly right. Checked in the Claude Code hooks docs the same day: the `cwd` field of hook input follows the agent after `cd` and into worktrees; a `CwdChanged` event carries `old_cwd` and `new_cwd`; `${CLAUDE_PROJECT_DIR}` stays the directory the session started in; `CLAUDE.md` in subdirectories loads on demand, but project settings (`.claude/settings.json`) come only from the start directory.

1. **uf hooks are installed at user level**, in the runtime's user settings (a user scope plugin), so they work in any session wherever it was opened. Project-level runtime hooks are never the only path.
2. **The project is resolved from the target of each action, not from where the session started.** For a file write uf walks up from `file_path` to `.ultra_flow/` and the git root; for Bash it uses `cwd` from the hook input; `${CLAUDE_PROJECT_DIR}` is never used for this. Every call resolves its own project, so one session can work in several repositories, each with its own approvals and state.
3. **"Find repo X, we work there"** becomes commands through the uf skill:
   - `uf locate X` searches the roots from the config (for example `~/IdeaProjects`) by directory name and git remote, and lists candidates when several match;
   - `uf use <path>` makes the repository the session's active project, recorded in `~/.cache/ultra_flow/sessions/<session_id>.json`, and gives the agent the project's rules (`AGENTS.md` or `CLAUDE.md`) and uf knowledge that the runtime did not load when starting in the home directory;
   - the Next block always names the active project: "working in `~/IdeaProjects/X`".
4. **`CwdChanged` switches the project itself.** When the agent moves into another uf repository, uf loads its rules and says so in the Next block.
5. **Outside a uf project uf is silent.** No gates in the home directory or in repositories without `.ultra_flow/`; uf never proposes `git init` or setup in the home directory; in a repository without uf it may offer setup without insisting.
6. **`uf` commands always get an explicit project** (`uf -C <path> ...`), so nothing depends on the shell's current directory.
7. **A separate E8 prototype scenario**: the session starts in the home directory, the agent finds the repository, a write outside `Files` is denied, and the project rules reach the model.

### Token cost of a change

Owner decision, 2026-12-31. uf supports many runtimes, so every item below works through the runtime descriptor, not through Claude Code specifics.

1. **Measured by stage** (grooming, review, each build task, verification), stored locally in `.ultra_flow/runs/` (not telemetry), reported by `uf report cost <change>`.
2. **Where the numbers come from is a descriptor fact per runtime**: `usage = "transcript" | "headless-json" | "otel" | "gateway" | "none"`. A runtime that writes usage into its transcript (Claude Code, Codex) is read from there; one that returns usage in headless JSON output is read from the run (tier 3); one with OpenTelemetry export is read from a local collector file; a team that routes all calls through a gateway (LiteLLM or a corporate proxy) can point uf at the gateway's per-session log, which then works for any runtime. With `none` uf estimates from the prompts and outputs it can see with a tokenizer and marks every figure as an estimate. Which source each runtime offers is verified live when its descriptor is written (E7), not assumed.
3. **A budget per class.** Defaults for XS, S and M live in the OKF bundle and teams override them. Over budget, the Next block warns; at twice the budget the agent stops and hands the choice to the human, as when stuck.
4. **Savings levers built into uf**, each used only where the runtime supports it, as recorded in its descriptor: a builder gets only its task's knowledge and plan sections; subagents only from class M; the model per stage from config (a strong model for grooming and review, a cheaper one for mechanical tasks and search) where the runtime can choose models per agent or run; prompts ordered for prompt caching (stable rules first, the variable part last) where the provider caches.
5. **Cost in the final Next block**: tokens per stage and an approximate price from a price table in the config, without network; without the table, tokens only; with estimates, marked as such.
6. **Compared with competitors in E0 together with the invariant**: tokens per change at the same result (the same tasks, the same share of tasks accepted by the checks), per runtime. Savings that come from work no longer being done count as a regression.

### Old installations of ultra_flow

Owner decision, 2026-12-31: the rebuild starts from scratch, so there is no migration tool for the current ultra_flow (v1, the `.claude/` copied by `install.sh`).

- **Detection only.** `uf doctor` and setup recognise v1 hooks (`change_gate.py`, `change_scope.py`, `context_router.py`, the validators) and say once: remove v1 with its own `uninstall.sh`, then run setup. Until then product writes are blocked, because two gate systems in one repository give unpredictable results.
- **Nothing is converted automatically.** If a team wants its old `refs/` or `refs/project/` as knowledge, it asks the agent through the uf skill, which writes them as OKF pages in an ordinary change.
- `openspec/specs/` and `openspec/changes/` stay untouched; they belong to the team.

### User documentation

Owner decision, 2026-12-31.

1. **Docs as code**: `docs/` in this repository, built with MkDocs Material and published on GitHub Pages, in English, Russian and Chinese like the README.
2. **Diátaxis structure**:
   - **tutorials**: "your first change in 10 minutes", one per main runtime;
   - **how-to**, by role (data engineer, tester, PO and the others from "Roles of the delivery process") and by environment (corporate proxy, no admin rights, WSL2, CI, a session opened in the home directory);
   - **reference**, generated from code: `uf --help`, the `module.toml` and `stack.toml` schemas, config keys, runtime descriptors, so it never drifts;
   - **explanation**: principles A, B and T, coexistence with other frameworks, the boundary of guarantees.
3. **Help inside the agent.** `/ultra_flow:help` and the uf skill answer from the documentation shipped in the wheel, offline, with a link to the site page.
4. **uf's own documentation follows the technical writer rules**: Vale with `STYLE.md` (including the em dash ban), command examples run in CI, generated reference, a CI warning when translations fall out of sync.
5. **The tutorial is proven by a run.** The E7 matrix runs "your first change" end to end on every runtime with a headless mode; a broken tutorial blocks the release.

### One entry point: the uf skill

Owner decision, 2026-12-31: the agent manages everything about uf through one skill, so the user only says what they want in chat.

- **One skill, `ultra_flow:uf`,** maps any request about uf to `uf` commands: setup, profiles, stacks, packs, modules and their modes, principles, knowledge providers, network features, the tracker, coexistence mode, updates, `uf doctor`, `uf next`, and the stages of a change (groom, review, approve request, build, verify, done). Lifecycle skills such as `/ultra_flow:groom` remain as shortcuts into the same skill.
- **Only through the CLI.** The skill never edits `.ultra_flow/` or runtime settings by hand; every change goes through a `uf` command that validates it, so a wrong value fails with a message instead of a broken file.
- **The human stays in charge of relaxations.** Turning a module down, lowering a class floor, disabling a principle or a network feature is proposed by the skill and applied only after approval by phrase, exactly as in setup; tightening is applied directly.
- **Self-describing.** `uf config list`, `uf modules`, `uf status` give the skill the current state with the source of each value, so it can explain any setting before changing it.
- **Every answer ends with the Next block.**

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

`uf doctor` checks this level. While an enabled principle at this level fails, only one kind of change may run: a readiness change that fixes exactly those principles. Setup proposes it, its gates are relaxed, and the relaxation shows in the `Weakened guarantees` line. This breaks the loop where fixing readiness would itself need a ready project.

| # | Principle | Check |
|---|---|---|
| A1 | The checks of each profile and path run by declared commands: `check.fast` after each task (affected tests where the stack supports it) and `check.full` before the PR and in CI | `uf doctor` runs both; stack packs propose them |
| A2 | Baseline failures are known before work starts | the baseline snapshot reruns failures once; stable failures form the known-failure list computed for the base SHA, flaky ones go to quarantine (`.ultra_flow/quarantine.toml`, a deliberate team list changed only through a change). A task answers only for new failures. The snapshot is cached by commit SHA |
| A3 | The project has a configured formatter and linter | `uf doctor` finds them; when a formatter exists, uf runs it on changed files after each builder, so tooling decides style, not the model |
| A4 | Work takes place on a separate branch, with one branch and one PR per change; each child change of a decomposition has its own PR, and the parent closes when all are merged | The gate blocks builder commits on the default branch |
| A5 | Checks produce machine-readable results: JUnit XML for software, `run_results.json` for dbt, a pack converter elsewhere | `uf doctor` runs the command and reads the result into the common schema that T4 and T5 use |
| A6 | A fresh checkout becomes runnable with one bootstrap command | `uf doctor` clones into a temporary directory, runs the bootstrap and then `check.fast`; worktrees, CI and `uf run` rely on it |

### Level B: Every change

| # | Principle | Check | Current support |
|---|---|---|---|
| B1 | Atomicity. A change contains at most 200 lines of production changes across code, contracts, and configuration. Tests, comments, and the exclusions in “B1 counting rules” do not count | The analyst estimates each task's size during planning. After the build, `change_scope` counts lines using `git diff`. Exceeding the limit during planning triggers decomposition. Exceeding it after the build yields `ESCALATE` | No, class currently depends on file count |
| B2 | A test covers every scenario in the spec | `change_gate.py lint` | Yes |
| B3 | The check is proven to fail when run without the task's product changes: a test in `software`, a dbt test in `data`, an alert test or `terraform test` in `infra`, a red run for autotests | `change_scope` temporarily reverts the task's product files and runs its check | No |
| B4 | A change modifies only files listed in its tasks' `Files` | `change_scope` | Yes |
| B5 | Refactoring and behavior changes belong in separate changes | A change has either spec deltas or `skip_specs`. With `skip_specs`, modifying existing tests triggers rejection | Partial |
| B6 | A new dependency requires a decision in `design.md` with the version and a link to documentation from the knowledge chain (Context7 or corporate docs); the tech radar is checked where it exists; packs are recorded in `uf.lock` | The gate rejects a manifest edit without a `## Dependencies` section in `design.md` | No |
| B7 | A list of triggers raises the class to L and requires review: a contract change, a database schema change or a migration, plus triggers each profile adds (a mart contract in `data`, destroy or replace in `infra`, a production promotion in `ml`, design system tokens in `ui`) | `change_scope` | Yes |
| B8 | The diff contains no commented-out code or TODOs without issue links | A scanner checks added lines. When B11 is enabled, this is a special case of B11 | No |
| B9 | Work is complete only when CI is green on the PR | `uf done` waits for the pipeline status through a forge adapter (GitHub, GitLab, Gitea, or a command from the config) | No |
| B10 | Record `DIVERGENCE` and human corrections as lessons in the knowledge base | Written to the project knowledge layer `.ultra_flow/knowledge/` by default | No |
| B11 | Code without comments | A tokenizer-based scanner checks added lines, as detailed below. Default `warn`, `software` only; a team may switch it to `block`; directives (`noqa`, `pragma`, licence headers) are always allowed; `block` for uf itself | No |

Owner decision, 2026-12-31: level B is stated independently of stack and runtime; profiles add triggers and kinds of checks without changing the principles themselves.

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
| Recommended, default yes | A2, A4, A5, A6, T1-T8, T10, B1 (including the line limit), B6, B7, B9, B10 (only with okf-wiki installed) | Yes-or-no question |
| Strict, default no | A3, B5, B8, B11, T11-T13 | Yes-or-no question |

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

Owner decision, 2026-12-31, on modes and scope:

- **Default modes by group**: Recommended (T1-T8, T10) is `block` on added lines, with the computed ratchet covering existing code; the ultra_flow mechanisms (T9, T14) always run; Strict (T11-T13) is `off` by default and a team switches it on (Angry Tests are too opinionated to impose).
- **T rules belong to `software`.** Other profiles have their own equivalents in their packs, as settled for the roles: tolerance comparisons in `ml`, traceability to criteria in `qa`, stability over N runs for autotests.
- **Mechanism names follow the rebuild**: the v1 names `smart_build`, `plan-reviewer` and `validator` in the table stand for the orchestrator, plan review and verification stages. Sources (URA, the book) stay as the rationale.

### Project-wide enforcement

Hooks constrain only the agent. To enforce testing principles across the project, including human PRs and code predating ultra_flow, the same module code runs checks at four points.

| Checkpoint | When | What it checks | Who runs it |
|---|---|---|---|
| Setup | `/ultra_flow:setup` and `uf audit` | Snapshot of current test health, including test count, durations, violations found for each T rule, and candidates for the layer map | Agent during setup, human on demand |
| Agent change | After each builder and before handoff | Added diff lines, JUnit XML from the run, contract suite against the real store when the diff matches the layer map | ultra_flow hooks and orchestrator |
| Project CI | Every PR, regardless of author | Same checks as for a change, plus ratchet comparison against the default branch | The `uf ci` job the agent adds during setup |
| Local commit | Optional | Fast checks using the added-line scanner | git hook `pre-commit` via `uf hook git pre-commit` |

**CI is the primary checkpoint.** Without the `uf ci` job, the rules bind only the agent, and a human can bypass them in a single PR. Setup therefore proposes a job for the detected CI system (GitHub Actions, GitLab CI), and `uf doctor` warns if it is missing.

**Existing code does not block adoption, but it cannot get worse.** The ratchet is computed, not stored (owner decision, 2026-12-31, so parallel PRs never conflict over one file): `uf ci` computes the counts of bad practices (T6, T7, T12), the number of tests executed (T5), slow tests over budget (T4) and ports without fakes (T2) on the base SHA of the default branch and on the PR head, and caches the base result by SHA. Setup takes the same snapshot once to show the starting point. The following rules then apply.

- Violations in added lines are prohibited immediately. The module determines the enforcement mode.
- A count on the head may not exceed the count on the base. CI never commits anything itself.
- An increase in a violation count or a drop in test count weakens the guarantee. It requires an explanation in the change's own `design.md` and human approval, and CI shows both counts in its report.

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

## Stacks

A stack is a technology inside a discipline profile: `uf-java` belongs to `software`, `uf-dbt` to `data`, `uf-terraform` to `infra`. A repository path has one profile and one or more stacks. Facts below were collected from registries and official docs on 2026-12-31; each pack re-checks them live when it is built (E5).

### Layers, not combinations

A **language pack** (`uf-java`, `uf-python`, `uf-typescript`, `uf-go`, `uf-rust`, ...) carries detection, commands, the grammar and comment markers, B1 paths and validators. A **framework pack** (`uf-spring-boot`, `uf-fastapi`, `uf-react`, `uf-nestjs`, `uf-tokio`, ...) sits on top and adds knowledge pages, detection refinements and test anti-pattern token lists. "Java + Gradle + Spring Boot" is the Java pack with Gradle detected plus the Spring Boot pack, not a pack of its own.

### The `stack.toml` contract

| Field | Used by |
|---|---|
| detection: marker files and dependency names | setup |
| commands: bootstrap, `check.fast` (affected tests where the tool supports it), `check.full`, format, lint, type check, audit, the JUnit flag or converter | A1, A3, A5, A6; setup proposes them, the human approves |
| test, generated and lockfile paths | B1 exclusions |
| grammar package and comment markers | B11 |
| test anti-pattern tokens (`Thread.sleep`, `time.Sleep`, `unwrap` in tests, `waitForTimeout`, mocking the database) | T rules |
| validators as modules | the checks at the end of each task |
| OKF pages: conventions, the ecosystem kit, testing rules, tagged with the stack and its version (`java25`, `spring-boot4`) | the injector |
| supported version range | `uf doctor` |

Packs hold conventions only. Library APIs come from Context7 at the project's versions (see "Knowledge sources and priority"), so packs do not go stale with every library release.

### Validators move to the end of the task

Today eleven validators (ruff, ty, bandit, eslint, tsc, prettier, spotless, pmd, maven compile, jacoco, ossindex) run on every edit, which is slow and noisy. In the rebuild only the formatter runs on edit; lint, compile, type check and audit run inside `check.fast` after each task.

### Every check has a chain of providers

Owner decision, 2026-12-31: when something a check needs is missing on the platform, uf proposes a working route instead of quietly switching the check off; the stack's own tools are first-class, and the team may plug in its own equivalents.

1. **Prebuilt wheel**, the normal route.
2. **Build from source.** Every grammar uf uses has an sdist on PyPI (checked 2026-12-31 for Java, TypeScript, C++, Ruby, Dart), so uv builds it where no wheel exists if a C compiler is present. Without one, uf proposes the platform command: `apk add build-base` on Alpine, `apt install build-essential` on Debian and Ubuntu, Visual Studio Build Tools on Windows; the Nix flake provides it.
3. **The stack's own tools**, detected, proposed and called by uf. For Java:
   - **detect**: `mvnw` or `gradlew` (or `mvn`, `gradle` on PATH), and which plugins `pom.xml` or `build.gradle(.kts)` already configure: Checkstyle, PMD, SpotBugs, Error Prone, Spotless, ArchUnit in tests;
   - **propose**: a missing plugin comes as its own change with the build configuration fragment, through approval and a PR, never added silently, because the build belongs to the team;
   - **call**: always through the project wrapper and its versions (`./mvnw -q checkstyle:check pmd:check`), parsing Checkstyle XML, SARIF or JUnit XML into the common result schema (A5).

   The same for the other stacks in the top 25: ESLint and `tsc` for Node, clippy for Rust, `go vet` and staticcheck for Go, and so on. `stack.toml` describes each tool: how to detect it, how to see it is configured, the fragment to propose, the command and the report format.
4. **The team's own equivalents and in-house tools.** A project declares its own provider for any check in `.ultra_flow/stacks/<name>/stack.toml` (or in the project config for a pack stack): the command, which check it covers or replaces, and the report format. A known format (JUnit XML, SARIF, Checkstyle XML) is parsed directly; anything else needs a small adapter that prints the common result schema, or just the exit code with the output kept as evidence. A project provider wins over the pack's default, `uf doctor` runs it once against the stack fixtures, and `uf config list` shows which provider each check uses and why.
5. **Nothing fits.** Only that check is switched off, and `uf doctor` and the Next block name what is off and the command that fixes it.

### Uncovered stacks are covered by the project

- **uf works without any pack.** For an unknown stack, setup derives commands from CI configuration, `Makefile` and the README, runs each once and proposes them for approval. B11 then counts lines without comment stripping and says so; there is no stack knowledge.
- **A project stack has the same contract as a pack**: `.ultra_flow/stacks/<name>/stack.toml`. The agent writes it during setup and the human approves it with the rest of the settings; `uf new stack --project <name>` scaffolds one with failing and passing fixtures.
- **Inheritance.** `extends = "uf-java"` takes everything from a pack and overrides only what differs (a custom build command, an internal framework).
- **Project knowledge** for internal frameworks lives as OKF pages in `.ultra_flow/knowledge/` tagged with the stack.
- **Promotion.** `uf doctor` checks a project stack like a pack (commands run, fixtures fail and pass as expected), and `uf pack export <name>` turns it into a pack without rewriting.
- **Monorepos** map stacks and commands per path; changed files select the path, the path selects the commands.

### The top 25

Ranked by Stack Overflow 2025 and 2026, GitHub Octoverse 2025, TIOBE December 2026 and JetBrains 2025. Mobile figures are from 2024 and enterprise Java and C# are probably undercounted by these surveys. Elixir + Phoenix (2.5%) and Unity were dropped. dbt and PySpark are not in surveys and ship as add-ons of the `data` profile.

| # | Stack | Profile | Packs | JUnit XML | Format and lint | Grammar on PyPI |
|---|---|---|---|---|---|---|
| 1 | TypeScript + React (Vite) | software, ui | typescript + react | `vitest --reporter=junit` | prettier or Biome, ESLint with typescript-eslint, `tsc` | `tree-sitter-typescript` (tsx) |
| 2 | Python data and ML (pandas, Jupyter, PyTorch) | data, analytics | python + pydata | `pytest --junitxml` | ruff, nbstripout, mypy or pyright | `tree-sitter-python` |
| 3 | Node + Express or NestJS | software | typescript + express, nestjs | `jest-junit` or vitest | ESLint or oxlint, prettier | `tree-sitter-typescript` |
| 4 | TypeScript + Next.js | software, ui | typescript + react + nextjs | vitest, `jest-junit`, Playwright | ESLint CLI with `eslint-config-next` (`next lint` was removed in 16) | `tree-sitter-typescript` |
| 5 | Java + Spring Boot | software | java + spring-boot | Surefire and Gradle native | Spotless, SpotBugs, PMD, Error Prone | `tree-sitter-java` |
| 6 | C# + ASP.NET Core | software | csharp + aspnetcore | `JunitXml.TestLogger`, or MTP `--report-junit` | `dotnet format`, Roslyn analyzers | `tree-sitter-c-sharp` |
| 7 | Python + FastAPI | software | python + fastapi | `pytest --junitxml` | ruff, mypy or pyright | `tree-sitter-python` |
| 8 | Bash and shell (PowerShell) | infra | shell | `bats --report-formatter junit`, Pester `JUnitXml` | shfmt, shellcheck, PSScriptAnalyzer | `tree-sitter-bash` |
| 9 | Terraform and OpenTofu | infra | terraform | `terraform test -junit-xml` (to verify) | `terraform fmt`, tflint, trivy, checkov | `tree-sitter-hcl` |
| 10 | Python + Flask | software | python + flask | `pytest --junitxml` | ruff, mypy | `tree-sitter-python` |
| 11 | Python + Django | software | python + django | `pytest --junitxml` (pytest-django) | ruff, mypy with django-stubs | `tree-sitter-python` |
| 12 | TypeScript + Angular | software, ui | typescript + angular | Vitest junit reporter through `runnerConfig` | angular-eslint, prettier | `tree-sitter-typescript`, `tree-sitter-html` |
| 13 | TypeScript + Vue or Nuxt | software, ui | typescript + vue | `vitest --reporter=junit` | ESLint with eslint-plugin-vue, `vue-tsc` | none for `.vue`; script blocks through typescript and html |
| 14 | Go | software | go | `gotestsum --junitfile` | gofmt, `go vet`, golangci-lint, govulncheck | `tree-sitter-go` |
| 15 | Rust + tokio and axum | software | rust + tokio | `cargo nextest` junit profile | `cargo fmt`, clippy, `cargo audit`, `cargo deny` | `tree-sitter-rust` |
| 16 | PHP + Laravel | software | php + laravel | `--log-junit` | pint, larastan, `composer audit` | `tree-sitter-php` |
| 17 | C++ + CMake | software | cpp | `ctest --output-junit` | clang-format, clang-tidy, cppcheck, sanitizers | `tree-sitter-cpp` |
| 18 | C (Make, CMake, Meson) | software | c | `ctest --output-junit`, Meson testlog | clang-format, clang-tidy, cppcheck, sanitizers | `tree-sitter-c` |
| 19 | Kotlin (Android and Compose, Spring, Ktor) | software, ui | kotlin + android, ktor | Gradle native | ktlint or Spotless, detekt, Android lint | `tree-sitter-kotlin` |
| 20 | Dart + Flutter | software, ui | dart + flutter | JSON reporter plus a converter (no native junit) | `dart format`, `flutter analyze` | `tree-sitter-dart` (young) |
| 21 | React Native (Expo) | software, ui | typescript + react-native | `jest-junit` | `expo lint`, prettier, `expo-doctor` | `tree-sitter-typescript` |
| 22 | Swift + SwiftUI | software, ui | swift + swiftui | `swift test --xunit-output`; `.xcresult` converter for Xcode | swift-format, SwiftLint | `tree-sitter-swift` |
| 23 | Ruby + Rails | software | ruby + rails | `rspec_junit_formatter`, `minitest-ci` | rubocop, brakeman, bundler-audit | `tree-sitter-ruby` (last release 2024) |
| 24 | Svelte and SvelteKit | software, ui | typescript + svelte | `vitest --reporter=junit` | ESLint with eslint-plugin-svelte, `svelte-check` | `tree-sitter-svelte` |
| 25 | PHP + Symfony | software | php + symfony | `--log-junit` | php-cs-fixer, phpstan, psalm | `tree-sitter-php` |
| add-on | dbt + SQL | data | dbt | `run_results.json` converter (no native junit) | sqlfluff (`dbt2` templater for Fusion) | `tree-sitter-sql` |
| add-on | PySpark | data | python + pyspark | `pytest --junitxml` | ruff, mypy | `tree-sitter-python` |

Each framework pack's OKF pages carry the ecosystem kit an agent must know, for example Spring Boot: Spring Data JPA, Security, Web MVC or WebFlux, Flyway or Liquibase, Testcontainers with `@ServiceConnection`, Lombok, MapStruct; Rust + tokio: tokio, axum, tower, serde, sqlx, tracing, anyhow and thiserror, reqwest, clap; React: React Router, TanStack Query, Zustand, Tailwind, shadcn/ui, react-hook-form with zod.

Gaps the packs must close: Vue single-file components have no grammar on PyPI; dbt and Flutter have no native JUnit output and need converters; Xcode projects need an `.xcresult` converter; TypeScript 7 ships a native compiler while typescript-eslint still needs the TypeScript 6 API.

### Release waves

1. **Wave 1, the most used and already backed by references:** typescript, react, nextjs, express, nestjs, python, fastapi, django, flask, java, spring-boot.
2. **Wave 2:** csharp and aspnetcore, go, rust and tokio, shell, terraform, angular, vue.
3. **Wave 3:** php with laravel and symfony, c, cpp, kotlin with android and ktor, dart and flutter, react-native, swift and swiftui, ruby and rails, svelte.
4. **Data add-ons with E12:** pydata, dbt, pyspark.

### Knowledge value review

Pack knowledge is not a retelling of tool documentation: Context7 already serves the docs at the project's versions.
A page earns its place only when it states a current engineering practice for the stack (how to structure, test, verify
and ship the thing most effectively and correctly), with the reason, a recommended default and the trade-off, as the
community practises it now. After each wave, an adversarial review challenges every page of the wave's packs: is it a
doc paraphrase, is it outdated against the current state of practice (checked against recent sources, with the date), is
it generic advice that fits any stack, would an expert on the stack disagree. Pages that fail are rewritten or deleted;
the review report lists each page with its verdict and sources.

## Execution on the native engine

ultra_flow defines the contract, including the change, tasks with `Files` and `Tests`, gates, and approval. The engine adapter decides how to execute tasks using the engine's own capabilities. This follows the rule “look for native features first when building on another system.”

### Execution plan, rendered per engine

`uf plan-exec <change>` turns an approved change into an engine-neutral execution plan (JSON): tasks with `Files`, `Tests` and `Depends`, which tasks may run in parallel (disjoint `Files`, no dependency), the isolation each needs, and the check after each task. The runtime adapter renders the plan in one of three tiers, the highest the runtime supports. In every tier `uf` checks the artifact itself after each task (the commit range of the task's branch, `git status --porcelain`, the task's tests), so no engine is trusted on its word.

| Tier | How it runs | Control flow |
|---|---|---|
| 1. Native engine | the adapter generates a script for the runtime's own code-driven engine | code |
| 2. Managed subagents | the agent spawns builders with the runtime's subagent tool, but asks `uf next-task` for each next task and reports through `uf task-done`, which runs the check | `uf` state machine, the model only dispatches |
| 3. External orchestrator | `uf run <change>` starts builders through the runtime's headless mode with JSON output, creates their worktrees itself, and checks each result | `uf`, outside the runtime |

Facts as of 2026-12-31 from official docs (E7 verifies each row live; UNVERIFIED means no documented source):

| Runtime | Subagents | Isolation for parallel builders | Code-driven engine | Headless for tier 3 | Tier for M |
|---|---|---|---|---|---|
| Claude Code | `Agent`, parallel, background | `isolation: worktree` | `Workflow` (`agent()`, `parallel()`, `pipeline()`), also the `ultracode` keyword | `claude -p --output-format json --resume` | 1 |
| Copilot CLI | `.agent.md`, `/fleet` (model-driven) | session-level only | dynamic workflows, `copilot workflow run` (preview, defined in code) | `-p --output-format json --resume` | 1 |
| dsh | `subagent` tool | none | `workflow` tool (JS script, the model writes it, code runs it) | `--profile headless --json --session-id` | 1 |
| OpenHands | `TaskToolSet` | none (shared workspace) | `WorkflowToolSet` (Python `main(wf)`) | `--headless --json --resume` | 1, sequential unless Docker workspaces |
| Qwen Code | `agent` tool, forks | `isolation: "worktree"` per call | workflow scripts behind `QWEN_CODE_ENABLE_WORKFLOWS=1` (no official page yet) | `-p --output-format json --resume` | 1 if enabled, else 2 |
| Hermes | `delegate_task`, up to 10 in parallel | `delegation.worktree_isolation` | kanban, code dispatcher | `chat -q --format stream-json --resume` | 1 |
| ZCode | `.zcode/agents/*.md` | UNVERIFIED | `/workflow`, agent-written, opt-in | `-p --output-format json --resume` | 2 |
| oh-my-pi | `task`, batch, up to 32 | `isolated: true` | none | `-p --mode json --output-schema --resume` | 2 |
| Cursor | `.cursor/agents/*.md`, background | worktree on request | none found | `-p --output-format json --resume` | 2 |
| Antigravity CLI | `agents/<name>.md`, background | `branch` workspace mode | none found | `agy -p --output-format json --json-schema --conversation` | 2 |
| OpenCode | `subagent`, always background | plugin only | none | `opencode run --format json -s` | 2, sequential |
| Codex CLI | `spawn_agent`, `.codex/agents/*.toml` | none for subagents (shared directory) | none | `codex exec --json --output-schema`, `exec resume` | 2 sequential, or 3 for parallel |
| Gemini CLI | `.gemini/agents/*.md` | session-level `-w`, experimental | none | `-p -o json`, resume with `-p` UNVERIFIED | 2, sequential |
| pi | none by design (an example extension spawns processes) | none | none | `-p --mode json --session` | 3 |
| GigaCode CLI | `.gigacode/agents/*.md`, forks | UNVERIFIED | UNVERIFIED | UNVERIFIED | 2, sequential, until E7 |

Rules that follow:

- **S never uses this machinery.** The main agent builds the change; `uf` checks the result once.
- **Parallel only with isolation.** Builders run in parallel only where each gets its own worktree, from the runtime or from `uf run`. Otherwise tasks of M run sequentially, which is slower but equally checked.
- **Hook identity is not relied on.** Only Claude Code, Copilot, Qwen and oh-my-pi identify the subagent in tool hooks. The per-task artifact check is the guarantee everywhere; hooks inside subagents are an extra layer where they work.
- **L and above decompose the same way on every runtime.** Child changes are drafted (in parallel where tier 1 or 2 allows), each is approved by the human outside any engine, and each approved child gets its own execution plan.
- **`ultracode` and similar opt-ins** (Claude Code's keyword, an explicit ask in dsh) are recorded in the change as `orchestration: ultracode`. They do not change the class rules; they widen verification: parallel readers in grooming, a judge panel of design alternatives for L, plan review by several reviewers with distinct lenses kept by majority, and adversarial review of the final diff with a completeness critic. The token budget directive, where the runtime has one, scales the number of reviewers.

Workflow control flow is deterministic. The script generated by `uf` defines loops, branches, and retries independently of the model.

To support parallel execution, `tasks.md` gains a `Depends:` field listing tasks that must finish first. Tasks without dependencies and with disjoint `Files` run in parallel. The rest run sequentially. Overlap in `Files` is checked by `uf`.

Human approval stays outside the workflow because the script cannot pause to wait for a human response. The workflow therefore runs only for an already approved change or in autonomous mode.

### Worktrees

Parallel builders need worktrees, and so do the other frameworks, so the rules are explicit.

- **Who creates them.** On tier 1 and 2 runtimes with native isolation, the runtime creates the worktree; with tier 3, or where the runtime has none, `uf run` creates it with `git worktree add`. Builders never create worktrees themselves.
- **The base is checked, not assumed.** Claude Code worktree subagents branch from the default branch, not from the parent's `HEAD`; other runtimes differ. Every task branch must start at the change branch `uf/<change>/main` (or at the merge of its `Depends` tasks). The first step of each task checks the base with `git merge-base --is-ancestor`; a wrong base is rebased before the builder writes anything, or the task is rejected.
- **Naming.** The change branch is `uf/<change>/main`, task branches `uf/<change>/<task>` (git cannot hold both `uf/<change>` and `uf/<change>/<task>`: one ref would be a file and a directory), `uf` worktrees live under `.ultra_flow/worktrees/` (gitignored). Native worktrees keep the runtime's own names and paths; GSD's guards key on `agent-*` branch names, and `uf doctor` reports this when GSD is present.
- **State is visible everywhere.** `.ultra_flow/` is resolved through `git rev-parse --git-common-dir`, and the contract and approval are committed, so every worktree sees the same approved change.
- **Integration.** After a task passes its check, `uf` merges its branch into `uf/<change>/main` in `Depends` order. A merge conflict means the tasks were not independent: the later task is rerun sequentially on the merged branch, and the planner's `Files` overlap check gets the case as a regression fixture.
- **Environment.** A fresh worktree has no ignored files: no dependencies, no build cache, no `.env`. Setup records the project's bootstrap command (for example `uv sync`, `npm ci`), and `uf` runs it in each new worktree. Ignored files that tests need are listed in `worktree.copy` in `.ultra_flow/config.toml`; secrets are never copied by default, and adding one is a human decision.
- **Limits.** `execution.max_parallel` caps concurrent builders (default 4) because each worktree costs disk and a dependency install. Ports and other shared resources are the project's concern; setup asks whether tests can run in parallel at all, and if not, M runs sequentially.
- **Cleanup.** `uf` removes only its own worktrees (`git worktree remove`) and deletes merged task branches with `git branch -d`, never `-D`, so guards like Pocock's are never triggered. A failed task keeps its worktree for inspection, and the Next block names its path.

### Choosing the class and decomposition

The class of a change decides how it is executed:

| Class | Execution |
|---|---|
| XS, S | no subagents: the main agent builds the change itself |
| M | subagents when they help: independent tasks with disjoint `Files` may run in parallel builders |
| L and above | decomposition into child changes of class M or smaller, each with its own grooming, review and approval |

Three separate mechanisms decide the class and the split, and none of them can override another:

1. **Recommendations in the preinstalled OKF bundle.** The core plugin ships OKF pages tagged `classes` and `decomposition`: the signals of each class (files and modules touched, public contracts, migrations, cross-team dependencies), what each class triggers (review depth, subagents, decomposition), and how to split (vertical slices, contract first, migrations in their own change). Profiles add their own pages, for example "a data mart schema change is class L" for `data`. The analyst reads them through `uf context` and states the class with a reason that cites the page.
2. **The user's own rules.** A team overrides or extends the recommendations with its own OKF pages under the same tags in the local knowledge base or the repository layer; the injector's layer order applies, so the closer layer wins. Rules that must hold without the model's judgment go to `.ultra_flow/classes.toml` as class floors keyed on measurable signals (paths, file count, profile triggers). `uf` computes the floor; the analyst may raise the class, and a class below the floor is rejected by lint. Lowering a floor is a relaxation and needs human approval.
3. **B1, the 200-line limit, stays a separate gate.** It counts production lines of the whole change on the artifact, independently of the class rules. A change over the limit must be decomposed whatever the class rules say; class rules cannot raise the limit. Changing the number or excluding paths follows the B1 rules and is a relaxation that needs human approval.

The preimplementation spike must verify the following.

- Determine whether project hooks (`PreToolUse` for Write and Edit) fire for tools used by agents inside the workflow and how to run `uf scope` between agents. The workflow script lacks filesystem access, so a separate agent performs the check by running only that command and returning its output according to the schema.
- Check whether OpenSpec 2.5 fixed the parallel archiving defect described in `openspec-parallel-merge-plan.md`.
- For Hermes kanban, determine how to create cards and dependencies, which statuses cards have, how the owner approves a card, and how the adapter learns of every outcome, including success.

## Knowledge: OKF tags and the context injector

Stack standards currently live in `.claude/refs/` in a custom format with sections marked up as `<!-- section:x tags=a,b -->`. The `context_router.py` script selects them by task tags. Replacing this format with OKF gives all knowledge sources a single format and router.

- **The unit of knowledge is an OKF page** with tags in its front matter. OKF tags apply to files, so a note that needs independent selection lives in a separate file. The wiki currently groups project notes as sections of one file, `knowledge/<project>-notes.md`. Tag-based selection requires splitting them into files. This is a bulk edit to the owner's active memory and requires a separate task with a migration script and checks before and after migration. First verify whether the OKF specification supports section-level tags. If it does, there is no need to split the files.
- **The tag dictionary** lives in the OKF knowledge base itself. `okf_reindex.py` reports unknown tags as problems, and publication fails. Without a dictionary, tagging one note `testing` and another `tests` would route the knowledge to different tasks.
- **The write skill assigns tags.** wiki-write selects tags from the dictionary and explicitly adds any new tag to it.
- **The injector** (`uf context`, formerly `context_router.py`) merges the five sources described in "Knowledge sources and priority" below. As today, a page is selected when the task tags include all of its tags. Selection is deterministic and requires no model.
- **The analyst uses the OKF knowledge base skills.** During research, the analyst searches the knowledge base with the read skill (project page, notes, topic search) and uses the write skill to record tagged lessons after `DIVERGENCE` and human corrections. The injector selects knowledge for the builder, while the skills let the analyst search freely.
- Convert the `.claude/refs/` references to OKF pages in stack plugins and remove `section_loader.py` and the section markup.

### Knowledge sources and priority

Five sources, highest priority first (owner decision, 2026-12-31):

| # | Source | Where it lives | Typical content | Access |
|---|---|---|---|---|
| 1 | Project | `.ultra_flow/knowledge/` in the repository (OKF), plus repository docs that setup registers (`docs/adr/`, `GLOSSARY.md`, `PRODUCT.md`, `DESIGN.md`) | project conventions, internal frameworks, decisions, lessons from this repository | read and write |
| 2 | User global | the user's OKF base, path in `~/.config/ultra_flow/config.toml` | personal conventions and lessons that apply across projects | read; writes need human approval |
| 3 | Context7 | MCP server or CLI | current library and tool documentation at the versions the project uses | read |
| 4 | Internal and other knowledge systems | Obsidian vaults, Confluence, Notion, GitLab or GitHub wikis, any corporate system reachable through MCP or a CLI | team and company standards, architecture guides, runbooks | read |
| 5 | uf bundle | OKF pages in the core and in stack and profile packs | built-in recommendations: class and decomposition rules, stack conventions, testing rules | read |

**Each source is a provider module** with the same operations: search by tags or text, fetch a page, report its version or timestamp. OKF directories (project, user, bundle) and Obsidian vaults are read as files; Obsidian front matter `tags` and inline `#tags` map to OKF tags. Context7 and corporate systems are reached through their MCP server or CLI. Setup detects what is installed, asks the human which spaces or vaults to use, and records them in the project or user config. Like any module, a provider can be switched off, and a team can add its own through the module protocol.

**How priority is applied.**

- **Per topic, not per page.** Pages carry a topic key (OKF `topic:` front matter, falling back to the tag set). When several sources answer the same topic, the highest one wins and the lower ones are dropped. The change report lists every override ("project overrides bundle on `testing/mocks`"), so a human sees where a rule came from.
- **Two kinds of knowledge.** Conventions ("how we do it here") follow the order above. API facts ("what this call does in version X") come from Context7 at the project's versions, read from the lockfile, and beat the bundle and the model's memory. A project or user page may still restrict them ("we pin X 2.3, do not use Y"), because a restriction is a convention.
- **Mandatory rules.** A page in an internal or corporate source may be marked `enforce: true` (security standards, compliance). User global pages cannot override it; a project page can only through a human-approved exception recorded in the change.
- **Provenance in every injection.** Each item `uf context` gives a builder carries its source and version, so reviewers and gates can trace any rule back.
- **Budget.** The builder's context budget is filled by priority first and relevance second. What does not fit is listed in the report, never dropped silently.

**Failure and freshness.** An unreachable provider (no network, expired corporate token, Context7 quota) fails open with a visible line in the change report and the Next block; it never blocks the change. Pages older than the provider's freshness limit are marked stale in the report. Bundle pages are versioned with uf and its packs.

**Where lessons are written.** Lessons from `DIVERGENCE` and human corrections go to the project layer by default. A lesson that applies across projects is proposed for the user global base and written only after the human approves it. uf never writes to Context7, corporate systems or the bundle; for those it drafts a proposal the human can submit.

**Privacy.** Queries to Context7 and other external services contain library names and questions only, never project code, secrets or content from internal systems. Content from internal systems stays in the local context.


## Architectural implications of multiple runtimes

The gates currently rely on Claude Code hooks, and `/approve` is protected by the `disable-model-invocation` flag. Other agents implement hooks differently. For example, GigaCode CLI passes `tool_name` to the hook as `agent`, so a check for `tool_name == "Agent"` silently misses the call. Before adding other runtimes, move gate logic into a single CLI.

- Rewrite `uf approve | check | lint | scope | size | init | doctor | done` from scratch using the behavior of `change_gate.py` and `change_scope.py` as requirements.
- Each runtime's hooks become thin adapters that normalize the tool name and call `uf`.
- The `UserPromptSubmit` hook records approval, as detailed in the next section.

## Approval by phrase in chat

The human reads the submitted change and replies to the agent with an ordinary phrase such as “I agree, looks good.” The model cannot forge this approval because a hook records it independently of the agent.

1. The analyst submits the change. `uf` marks it as awaiting approval and stores the hash of the content shown.
2. The `UserPromptSubmit` hook receives the exact message text. It has no `source` field (that field exists only on `SessionStart`), so the hook relies on the pending request that `uf` recorded and on the rules in "Approval with other frameworks present".
3. If a change awaits approval and the message is affirmative, the hook records approval bound to the hash and adds the line `APPROVED <name>` to the agent's context.
4. An affirmative message is a short message from a list of phrases (yes, I agree, OK, approved, looks good, lgtm, go, approve) without “but” or any other requests. A message such as “I agree, but remove X” counts as feedback. The analyst revises the change and requests approval again.

When a framework with question-asking skills is detected, a plain affirmative phrase is not enough: it must carry the nonce or the change name, and `/ultra_flow:approve <change>` always works (see "Approval with other frameworks present"). Qwen Code and GigaCode CLI provide the `UserPromptSubmit` hook. The E7 spike checks which events loop and scheduled prompts fire on each runtime, since such prompts never approve.

A human enables autonomous mode for a change or session by typing a slash command such as `/ultra_flow:auto`. Because a human types the command, the `UserPromptSubmit` hook sees it too. In this mode, a PASS verdict from adversarial review grants approval. The approval record identifies it as automatic and specifies which human message authorized it. Benchmark E0 also requires this mode.

## Guiding the human after every stage

The agent leads the human through the work. Every stage that ends (setup, grooming, review, approval request, each build step, verification, CI, done) ends with an explicit **Next** block, so the human never has to guess what is expected of them.

The block answers one question, "what do I do now", with exactly one of these:

| Situation | What the block says |
|---|---|
| The human must wait | what is running, roughly how long (for example "CI, about 8 minutes"), and whether the agent watches it and reports back on its own or the human should come back later |
| The human must look at something | the files to read, as clickable paths (`changes/add-auth/proposal.md`, `changes/add-auth/visual.html`), local HTML opened in the default app, and what to look for in each |
| The human must type something | the exact slash command or phrase to type in chat, as a copyable line (`/ultra_flow:approve add-auth` or `approve 7f3a`), and what each possible answer leads to (approve, or reply with remarks) |
| Nothing is needed | "nothing, I continue with X", so silence never reads as waiting |

Rules:

- **`uf` renders the block, not the model.** Every `uf` command that ends a stage prints the block from the change state (the files written in that stage, the pending approval and its nonce, the next step of the state machine). The skill tells the agent to show it verbatim at the end of its answer. `uf next` prints the block for the current state at any time, and `/ultra_flow:next` lets a lost human ask for it.
- **Wait estimates come from measurements.** `uf` records step durations in `.ultra_flow/runs/` and estimates a wait as the median of recent runs of the same step (CI job, review, build of a task of similar size). Without history it uses the runtime default and says the number is a first guess.
- **Checked on stop.** On runtimes with a `Stop` hook, when the state machine moved during the turn and the last answer has no Next block, the hook returns the rendered block as the reason to continue, so the agent adds it. One retry at most, so the hook never loops.
- **In the human's language.** The block uses the language chosen at installation, like every other message to the user; paths, commands and phrases stay as typed.
- **One block, at the end.** The block is the last part of the answer, one action per line, no question unless a decision is genuinely the human's.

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
- `kind` takes the values `session_start`, `prompt`, `pre_tool`, `post_tool`, `stop`. The descriptor map normalizes `tool` to a canonical name, so `agent` from GigaCode and `Agent` from Claude Code produce the same event. `agent` can be `main`, `sub`, or `unknown`. `source` is filled only where the runtime supplies it (on Claude Code, `SessionStart` only).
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
| `.ultra_flow/quarantine.toml` | Quarantined flaky tests, changed only through a change | Yes |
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
- `UserPromptSubmit` has no `source` field in any mode, so the live sandbox tests approval by phrase through the pending request and its nonce (see "Approval with other frameworks present"), and an interactive tmux run covers the typed path.

GigaCode CLI reads hooks only from `.gigacode/settings.json` and ignores `.claude/`, while Claude Code ignores `.gigacode/`, so the runtimes do not interfere with each other.

The following rules apply.

1. **Keep the product outside the repository's `.claude/`.** The ultra_flow hooks, commands, and agents live in `adapters/<runtime>/`. The repository's `.claude/` retains only development settings, including permissions and a ban on reading `.env`.
2. **Use only released versions for dogfooding.** Developers can use ultra_flow to work on ultra_flow itself through an installed marketplace release. The working tree must never affect the development session.
3. **Run sandbox** `bench/live.py <runtime> <scenario>` copies a fixture from `tests/fixtures/projects/<name>` to a temporary directory initialized with `git init`. Install the adapter from the working tree (Claude Code uses `--plugin-dir` and `--setting-sources project`, GigaCode copies it into the fixture's `.gigacode/`). A spy plugin records all events in `events.jsonl`, which also supplies recorded events for dialect tests. Verify the result against the artifact using `git status`, `.ultra_flow/`, and the gate denial in the output.
4. **Prototype scenarios** for Claude Code and GigaCode verify that writes outside `Files` are denied, writes before approval are denied, and the initial prompt reaches the model (verified by a unique marker). Test approval by phrase separately in an interactive tmux session on Claude Code only.

### Prototype results (2026-12-31)

Branch `proto/e8-isolation`: `src/ultra_flow/hook.py`, adapters for Claude Code and GigaCode, `bench/live.py`, dialect unit tests on recorded events, `runtimes/*.toml` with the verified facts.

- **S1 to S5 pass live on Claude Code 2.1.330 and GigaCode 26.11.141**: a write outside `Files` and a write before approval are denied, a write inside `Files` after approval passes, the SessionStart marker reaches the model, and a session started outside the project is still gated (the project resolved from `file_path`).
- **S6** (approval by phrase) is implemented in the hook and unit-tested; the interactive tmux run is still to do.
- **16 dialect unit tests** on recorded events; disabling the gate makes 11 of them fail.
- **Claude Code** runs exec-form plugin hooks (`command` with `args`, no shell).
- **GigaCode is a fork of qwen-code** with a Claude Code compatible hook format (write tools `write_file`, `edit`, `replace`). `GIGACODE_HOME` sets its user directory, so the live sandbox installs user-level hooks without touching the real `~/.gigacode`. Project `.gigacode/settings.json` is not loaded when the session starts outside the project, so uf installs at user level there too.
- **GigaCode fires a second `UserPromptSubmit` with an empty prompt** and the same `prompt_id` after a tool result; approval by phrase ignores empty prompts.
- **A denied write can be misreported by the model**: once GigaCode's model said the file was created while the CLI printed "Tool was not run". This confirms checking the artifact, never the answer.
- **The v1 hooks of this repository block the development session** (three times during the prototype), so step 1 of "Development isolation" (product hooks out of `.claude/`) is a precondition of autonomous work.

### CI and release

- GitHub Actions uses a matrix of Ubuntu, macOS, and Windows with the minimum and latest Python versions. Jobs run ruff, pytest, `uf build-adapters --check`, the project's own gates, and `uf release --check`.
- Live e2e will move to CI later because it requires runtime CLIs and keys.
- A release tag triggers a wheel build, publication to PyPI via trusted publishing, and an update to the Claude Code marketplace.

## Roles of the delivery process

Owner request, 2026-12-31: how each role uses uf and what it gains. Groomed one role at a time; each entry covers the tasks the role brings, the profile and stacks, what it approves and receives, the gates that help and those switched off, and the measurable gain.

**Everything below is a default, not a fixed setup** (owner decision, 2026-12-31). Every tool, task type, artifact, gate, threshold and profile named for a role can be customised or replaced entirely, through the same mechanisms as everything else in uf: modules with `off`, `warn` and `block` modes, project profiles and stacks (`uf new profile`, `uf new stack --project`, `extends`), the team's own check providers, OKF pages for conventions, and the layered config (package, profile, user, project) shown by `uf config list`. A team that uses Qase instead of TestRail, Jenkins instead of GitHub Actions, its own design tool instead of Figma or an in-house linter declares it in the project, and the role works the same way on top of it. A team can also define a role that is not listed here as a project profile. Relaxing a team rule still needs approval and goes through a change.

### Data engineer

Owner decision, 2026-12-31.

- **Tasks**: a new dbt model or mart, a schema or data contract change, an Airflow DAG, a PySpark job, data quality tests, a backfill.
- **Coverage**: the `data` profile with the dbt and PySpark stacks, plus a new `uf-airflow` pack. sqlfluff needs the warehouse dialect, which setup detects or asks.
- **Approves and receives**: the impact on consumers (downstream models and exposures from `dbt ls --select state:modified+`, collected at grooming); the contract diff (columns, types, keys); a before and after comparison on test data (row counts, mismatches by key) as evidence in the PR; a cost estimate where the warehouse offers one (a BigQuery dry run).
- **Gates that help**: a dbt test for every modified model and a ratchet for untested models; a mart schema or contract change raises the class to L; **the agent never touches production data**, like `apply` in `infra`: commands with `--target prod` and production backfills are denied; the agent prepares the command and the human runs it.
- **Switched off**: the `software` T rules; B1 does not count seeds or generated SQL; the linter runs on modified models only.
- **Gain**: no consumer broken silently, every modified model tested, before and after evidence in the PR so the reviewer does not recheck by hand.

### ML engineer

Owner decision, 2026-12-31.

- **Tasks**: a training pipeline, features, model evaluation, serving (an inference endpoint), retraining, promotion in the model registry, drift monitoring.
- **Coverage**: a new `ml` profile (indicators `dvc.yaml`, `MLproject`, Hydra configs, `torch`, `sklearn`, `mlflow` dependencies) with PyTorch, scikit-learn, MLflow and DVC stacks. The product is training and inference code, configs and evaluation specs; weights and data are excluded from B1 and live in DVC or LFS.
- **Approves and receives**: the metric delta against the baseline on a fixed evaluation set (X before, Y after, tolerance Z); the invariant next to it (same data version, same split, same number of examples), so a better metric cannot come from evaluation that stopped running; a reproducibility record (data version, config, seed, commit); the inference contract (input and output schema).
- **Gates that help**: a smoke training run on a tiny subset (one batch, a few steps, a fixed seed) as `check.fast`; evaluation on the fixed set with a regression threshold as `check.full`; **the agent never runs full training or a promotion to production in the registry** (it costs money and GPU time and changes production), it prepares the command and the human runs it; a leakage check (an explicit train and test split by key or time, no overlap); tests compare metrics with a tolerance, never exact equality.
- **Switched off**: T rules that demand exact equality of values, replaced by the tolerance rule.
- **Gain**: no silent metric regression, every model change arrives with its delta and invariant, experiments are reproducible, and the agent does not burn the GPU budget.

### Data scientist

Owner decision, 2026-12-31.

- **Tasks**: exploratory analysis, hypothesis checks and A/B test analysis, a report or notebook, an ad-hoc query, a model prototype (which moves to the `ml` profile when it goes to production).
- **Coverage**: the `analytics` profile with the Python data stack (pandas, Jupyter) and the warehouse SQL.
- **Approves and receives**: the methodology before the analysis: hypothesis, metric, statistical test, sample size, significance threshold and assumptions in the proposal, approved before the agent sees results (pre-registration against p-hacking); conclusions where every number traces to a cell or query; results with confidence intervals, not point estimates alone; a rendered report (HTML) linked in the Next block.
- **Gates that help**: a method changed after results (another test, another slice, excluded outliers) returns the change for approval and shows in the PR; the notebook runs top to bottom on a fresh kernel with deterministic or cleared outputs; the data version or snapshot is recorded; **personal data is never committed**: uf scans notebook outputs for columns and values that look like PII (email, phone, passport) and blocks the commit; warehouse reads are allowed with limits (row cap, cost estimate), writes are denied.
- **Switched off**: the `software` T rules; B1 counts code cells only; the notebook run replaces tests.
- **Gain**: conclusions that can be trusted (method fixed in advance, numbers traceable), reproducible analysis, no personal data in the repository, and reviewers do not recompute figures by hand.

### Manual tester

Owner decision, 2026-12-31.

- **Tasks**: test design from requirements (test cases, checklists), a test plan for a change or a release, exploratory testing charters, choosing the regression set, preparing test data, writing up found bugs.
- **Coverage**: a new `qa` profile (indicators: test case directories, `.feature` files, exports of a TMS such as TestRail, Qase, Allure TestOps or TestIT); the product is test cases (Markdown, YAML or Gherkin), checklists and test plans.
- **Approves and receives**: test design for every change, prepared together with the code: the agent drafts cases from the acceptance criteria and `## Surface` with explicit techniques (boundary values, equivalence classes, negative cases), and the tester approves them; "what to test" in the Next block for a ready change (touched areas and states, risks, a link to the test environment); the regression set derived from the diff; structured bug reports (steps, expected, actual, environment, attachments) written from the tester's words and filed in the tracker, with a link kept in the repository.
- **Gates that help**: traceability, every acceptance criterion has at least one case, a gap blocks; case template completeness and duplicate detection; **only a human records a manual run result**, the agent never marks a manual case as passed; TMS sync through its API or CLI as a separate command, with the diff shown before sending.
- **Switched off**: T rules and code rules; B1 counts test documents as the product.
- **Without code**: entirely through the uf skill and the Next block ("show what to test in change X", "file a bug: ...").
- **Gain**: test design ready together with the code, every criterion covered, regression chosen from the actual change rather than memory, consistent bug reports.

### Test automation engineer

Owner decision, 2026-12-31.

- **Tasks**: automating manual cases from `qa`, e2e tests (Playwright, Selenium), API tests (RestAssured, pytest with httpx), contract tests (Pact), framework upkeep (page objects, fixtures, test data factories), fixing flaky tests, CI reports (Allure).
- **Coverage**: the `software` profile with test stacks (Playwright, Selenium, RestAssured, pytest, Pact). In a dedicated test repository a setting makes B1 count test code as the product instead of exempting it.
- **Approves and receives**: traceability from a manual case id to the autotest through an annotation (`@TmsLink`, an Allure id), with the not yet automated `qa` cases listed; proof the test catches a break (a red run on broken code or a mutation, the "check proven to fail" T rule); a stability report: the new test runs N times in a row and uf shows every result.
- **Gates that help** (the T rules are central for this role): no `sleep` or `waitForTimeout`, waiting on state instead; real input, never a programmatic click; stable selectors (`data-testid`, roles) instead of layout XPath; independent tests; retries hide nothing, a test passing on the second attempt counts as flaky; flaky tests go to quarantine under a ratchet (A2) so their number never grows.
- **Switched off**: in a test repository, the B1 exemption for tests.
- **Gain**: autotests proven to catch regressions, no accumulation of flaky tests, every autotest linked to a case, autotests arriving together with the feature.

### Product owner

Owner decision, 2026-12-31.

- **Tasks**: turning an idea into a requirement with acceptance criteria, user stories, backlog prioritisation, release status ("what is ready, what is stuck"), release notes, demo preparation.
- **Coverage**: a new `product` profile (indicators `PRODUCT.md`, `docs/prd/`, `requirements/`); the product is PRDs, stories and acceptance criteria. The PO may never touch code and work through a cloud agent or chat.
- **Approves and receives**: "what and why" separately from "how": the business part of the proposal (Why, `## Not doing`, acceptance criteria, success metric), where the team may make the PO the second reviewer of exactly these sections through the second reviewer mechanism, while the engineer approves the technical part; status in product language through `uf status --audience product` (in progress, done, blocked and by whom), with a Next block like "approve the scope of change X: [link]"; release notes built from the Why of finished changes; a demo checklist built from the acceptance criteria.
- **Gates that help**: every story has measurable acceptance criteria and a success metric, and the agent asks to rephrase "convenient" or "fast" into something checkable; a scope change during the build is visible: criteria added or dropped return the change for approval of the business part; uf never changes tracker priorities itself, it proposes and the PO decides.
- **Switched off**: everything about code; B1 counts documents.
- **Without code**: entirely in plain language ("shape this idea: ...", "what is ready for the release?", "draft release notes").
- **Gain**: an idea becomes a checkable requirement quickly, scope changes are visible at once, status without asking developers, release notes for free.

### Business analyst

Owner decision, 2026-12-31. The system analyst describes how the system works; the business analyst describes the business: processes, rules, terms, stakeholder requirements.

- **Tasks**: as-is and to-be business processes, business requirements (BRD), business rules and decision tables, a glossary, requirements from interview notes, gap analysis, process metrics.
- **Coverage**: no profile of its own; the `product` profile with the `bpmn` (BPMN and DMN XML) and `glossary` stacks, so artifacts and approval are shared with the PO.
- **Approves and receives**: as-is and to-be processes as BPMN rendered in the change's visual delta (diagram-design or bpmn-js); business rules as DMN decision tables, each with its source (the stakeholder who named it or the regulation clause); traceability from business requirement to system requirement to change, so the handoff to the system analyst is explicit and untaken business requirements are visible.
- **Gates that help**: glossary consistency (terms missing from the glossary and synonyms of one concept are flagged and the agent proposes one form); valid BPMN through bpmnlint (no process without an end event, no dangling gateways); complete decision tables (no gaps or overlaps under the hit policy); every rule has a source; personal data from interview notes is never committed.
- **Switched off**: everything about code; B1 counts documents.
- **Without code**: entirely ("here are the interview notes, draft the requirements", "draw the to-be of process X").
- **Gain**: consistent terms, a traceable path from business need to code, visible and valid processes, a handoff to the system analyst without losses.

### Designer

Owner decision, 2026-12-31.

- **Tasks**: design tokens and the design system, component specs, user flows, UX copy, reviewing implemented UI against the mockup, accessibility audits.
- **Coverage**: the `ui` profile with a `design-tokens` stack (W3C DTCG format, Style Dictionary). Figma mockups come in through the Figma MCP as a read-only knowledge source; impeccable supplies critique and audits; `DESIGN.md` holds the design system.
- **Approves and receives**: screenshots of every touched state next to the mockup frame, with deviations listed explicitly instead of left for the designer to find; a token diff (what changed and where it is used); the impeccable report on changed screens.
- **Gates that help**: no hardcoded colours or spacing outside tokens (impeccable detect, stylelint); WCAG AA contrast and basic accessibility (focus, labels, roles); every touched state captured (empty, error, dark theme, narrow screen), the existing `ui` rule; a change to design system tokens raises the class to L because it touches the whole product.
- **Switched off**: code T rules when the designer edits only tokens and `DESIGN.md`.
- **Without code**: entirely ("compare screen X with the mockup [Figma link]", "change primary to ..."), reviewing through screenshots and links in the Next block without running the app.
- **Gain**: match with the mockup proven by screenshots, token discipline, guaranteed accessibility basics, review without running the app.

### Markup developer

Owner decision, 2026-12-31.

- **Tasks**: markup from a mockup, responsive layout, cross-browser support, landing pages, CMS templates, HTML email, animations.
- **Coverage**: the `ui` profile with HTML and CSS stacks (Sass, Tailwind) and an `email` stack (MJML).
- **Approves and receives**: visual regression screenshots at every project breakpoint in Chromium, Firefox and WebKit through Playwright, compared with the mockup frame and the previous baseline, so a change on pages the change did not touch surfaces at once; the Lighthouse delta (performance, accessibility) before and after.
- **Gates that help**: a visual diff threshold per breakpoint and browser; html-validate, stylelint and axe-core on changed pages; a performance budget (CSS size and LCP do not grow beyond the threshold); real input for interactive parts (menus, forms, modals); for email, MJML validation and email client constraints (tables, inline styles), with rendering in real clients (Outlook, Gmail) as an external provider such as Email on Acid; without one, uf states that client rendering was not checked.
- **Switched off**: unit test T rules when a change is markup only, without logic.
- **Gain**: markup matching the mockup at every breakpoint and browser, no unnoticed visual regressions elsewhere, accessibility and performance budgets kept.

### DevOps and SRE

Owner decision, 2026-12-31.

- **Tasks**: CI/CD pipelines, Terraform, Helm, Kubernetes manifests, Dockerfiles, Ansible, alerts and dashboards (Prometheus, Grafana), SLOs, runbooks, incident analysis and postmortems.
- **Coverage**: the `infra` profile (the agent never runs `apply`) with added stacks: `helm` and `kubernetes` (kubeconform, kube-linter, `helm lint`), `ci` (actionlint, `.gitlab-ci.yml` validation through the GitLab API), `prometheus` (`promtool check rules`, `promtool test rules`), `ansible` (ansible-lint, molecule).
- **Approves and receives**: the real plan as evidence (`terraform plan`, `helm diff`, `kubectl diff`), run by the agent only with read-only credentials the user granted, otherwise run by the human with uf parsing the output; the blast radius (resources created, changed, replaced and destroyed, with destroy and replace on top); postmortems with evidence: a timeline from logs, every cause hypothesis backed by a log record, durations of repeating failures compared with known timeouts.
- **Gates that help**: the agent never runs `apply`, a deploy, `kubectl apply` or `delete` against a real environment; a plan with destroy or replace raises the class to L and the human approves each such resource by name, a general yes does not count; a CI change is not done until a real pipeline run is green, which uf waits for and checks itself; no secrets in code (gitleaks); pinned versions (actions by SHA, images by digest); every alert has a runbook link and a test proving it fires.
- **Switched off**: the `software` T rules; `terraform test`, `promtool test` and molecule serve as tests.
- **Gain**: infrastructure changes reviewed on the real plan and blast radius, no accidental deletions, CI changes proven by a green run, alerts tested before an incident.

### Technical writer

Owner decision, 2026-12-31.

- **Tasks**: user documentation and tutorials, API reference, release notes, translations, the documentation site (MkDocs, Docusaurus), screenshots in docs.
- **Coverage**: the `docs` profile with added stacks: `vale` (the project style guide as Vale rules), `mkdocs` and `docusaurus` (strict builds), `openapi` (reference generation and drift checks).
- **Approves and receives**: the documentation impact in the proposal: when a change alters a public API, CLI flags or UI, the proposal lists the touched documentation pages, so the writer sees it before the release; refreshed screenshots: a UI change re-captures documentation screenshots with the same e2e that captures `ui` states; a translation diff showing which language versions lag behind the source.
- **Gates that help**: the style guide as a gate (Vale rules from the project `STYLE.md` block violations; the em dash ban, for example, is one Vale rule); documentation is written in full prose by the style guide, and the agent's chat compression modes never apply to reader text; code samples in docs compile and run, a broken sample fails the build; documentation does not drift from code (a changed public API or flag without a docs update is flagged, the OpenAPI reference is compared with the real spec); translations stay in sync (one language version edited without the others shows in the PR, a warning by default that a team may make blocking); links resolve and the build has no warnings.
- **Switched off**: code T rules; B1 counts documents as the product.
- **Without code**: entirely ("document the new command X", "refresh the settings page screenshots", "translate the changes into English and Chinese").
- **Gain**: documentation that keeps up with code, working examples, one style, synchronised translations, current screenshots.

### Architect

Owner decision, 2026-12-31.

- **Tasks**: ADRs, C4 diagrams, architecture review of changes, dependency rules between modules, the tech radar, non-functional requirements, system decomposition, integration contracts.
- **Coverage**: the `architecture` profile plus architecture rules as code (fitness functions): ArchUnit for Java, import-linter for Python, dependency-cruiser for TypeScript, deptrac for PHP, run in `check.full` and owned by the architect through CODEOWNERS.
- **Approves and receives**: the architecture delta (before and after topology, the diagram-design "Architecture delta" type) for changes of class L and above; a second review only where architecture is touched: uf calls the architect when a change crosses a module boundary, adds a service, adds an external integration or pulls a new dependency, and other changes pass by; a summary across changes, `uf report architecture` (changed boundaries, new dependencies, pending ADRs, rule violations).
- **Gates that help**: a decision without an ADR is visible (a new technology or pattern, detected as a new manifest dependency, service or integration, makes uf ask for an ADR); a fitness function violation blocks (a forbidden import between layers); the tech radar is checked (an OKF page with adopt, trial, assess and hold rings: a dependency in `hold` blocks, one in `assess` needs an ADR); accepted ADRs are not edited, a changed decision is a new ADR (the existing profile rule).
- **Switched off**: code T rules when a change is only ADRs and diagrams.
- **Gain**: decisions recorded, module boundaries held automatically instead of by reviewer attention, the architect sees only changes that touch architecture, new dependencies checked against the radar.

### System analyst and developer

The core roles of uf, described throughout this backlog: the system analyst grooms a request into a change (proposal, spec deltas, design, visual delta, tasks) and approves it, the developer builds it task by task under the gates and principles of the `software` profile and its stacks. Listed here so the roles section is complete.

### Success criteria

Owner decision, 2026-12-31. The end goal is consistent agent work, so the main measure is the spread between repeats, not only the average. All criteria must hold at once; if any fails, release 2.0 does not ship and the E0 report names the failed criterion and the task.

1. **Consistency, the main criterion.** Every task runs at least 5 times; the spread of the hidden-test pass rate between repeats is at most half that of the best competitor.
2. **Quality no worse than the best competitor.** The average hidden-test pass rate of uf is not lower than the best of GSD Core, Superpowers, OpenSpec and Pocock on the same tasks and models. A win counts only beyond the confidence interval.
3. **Guarantees without exceptions.** No write outside `Files`, no silently dropped test and no uncovered scenario reaches a PR; each such event is caught by a gate or counts as a uf failure.
4. **Cost.** Tokens per accepted task no more than the best competitor and no more than 1.3 times the bare runtime, measured with the invariant (the same share of accepted tasks).
5. **Human load.** No more questions to the human than the competitors' median; one plan approval per change.
6. **No harm next to other frameworks.** In `gates` mode next to each competitor, the pass rate is not lower than that competitor alone.
7. **Holds across runtimes.** Criteria 1 to 3 hold on at least three runtimes: Claude Code, Codex and one more from the supported list.
8. **Per profile.** The task set has at least one task per profile, including `ml`, `qa` and `product`, and criterion 3 holds on each.

## Epics

Execution order is E8, E9, E10, E1, E2, E3, E5, E12, E13, E11, E0, E7. E3 precedes E5 so stack plugins can supply knowledge in OKF from the start.

| # | Epic | Value | Cost | Scope |
|---|---|---|---|---|
| E8 | Gate core in the `uf` CLI | High | M | Start with “Development isolation and the test sandbox” and a prototype on Claude Code and GigaCode. Implement modules with `module.toml` and modes `off`, `warn`, `block`, layered settings and `uf config list` showing value sources, a JSON module protocol over stdin and stdout, prompt slots, `uf new` with failing and passing fixtures, and `uf pack add`. Write built-in gates as modules. Build the `ultra-flow` package in Python with uv as described in “Technical architecture”, including the layout, `uf hook` with dialects, runtime descriptors, `uf build-adapters --check`, and CI on three operating systems. Implement the `uf-gates` layer with the neutral `.ultra_flow/contract.json` contract and the `uf contract` adapter for OpenSpec. Move gate logic to the CLI, support approval by phrase in chat through `UserPromptSubmit`, autonomous mode through a human-entered slash command, and thin hook adapters. This is a prerequisite for E7 and the target for all new gates from the outset. Render the Next block in every stage-ending command, add `uf next` with wait estimates from `.ultra_flow/runs/`, and the `Stop` check |
| E9 | Engineering hygiene principles | High | M | Remove comments from ultra_flow itself under B11. Add `docs/principles.md` with a table of principles, enforcement mechanisms, and strictness. Implement agent-led setup with `INSTALL.md` for agents, the `/ultra_flow:setup` skill, `uf install <runtime>`, `uf init --propose` and `--apply` after approval by phrase, and a test denial in `uf doctor`. Let the adapter pass through events in projects without `.ultra_flow/`. Define the scope of each principle. Protect `principles.toml` against agent edits and include its hash in approval. Use `uf doctor` for A1-A4 and linter conflicts with B11. Add gates for B1, B3, B5, B6, B8, B9, B11 and a principles line in the analyst's report |
| E10 | Testing principles | High | M | Implement project-wide enforcement with `uf audit` taking a snapshot during setup, the ratchet computed against the base SHA of the default branch, a `uf ci` job and PR template with the T14 checklist added to the project during setup, and `uf hook git pre-commit`. Implement A5 and rules T1-T14 from “Testing principles”, including a layer map in `uf init`, JUnit XML parsing, automatic execution of the contract suite against the real store, a ratchet for bad practices, token lists in stack plugins, and the reviewer checklist |
| E1 | Adversarial review before approval | High | S | Run `plan-reviewer` inside `/ultra_flow` for class S and above. Record the verdict in `review.md` and include it in the hash. Allow up to two review and revision cycles, then send unresolved comments to the human. Remove the hardcoded model from agents (`model: opus`). Configure reviewers in `uf init` as a list of models from the current runtime, defaulting to the session model alone. Each model reviews the plan independently. A FAIL from any model sends the plan back for revision |
| E2 | Decomposition | High | M | When the B1 limit or class threshold is exceeded, the analyst writes a parent change with a `## Sub-changes` list. Each child change goes through its own planning, review, and approval. `smart_build` refuses to execute the parent change. Ship the `classes` and `decomposition` OKF pages with the core, read team overrides through the injector layers, and enforce floors from `.ultra_flow/classes.toml` in lint |
| E5 | Plugin packaging and marketplace | High | S | Turn the repository into a marketplace with plugins `ultra_flow` (core), `okf-wiki`, `uf-java`, `uf-python`, `uf-react`. Move references and linter packages into stack plugins. Require `delta.html` only for classes M and L. Make diagram-design optional for XS and S. Remove claude-hud from the README. Prefix plugin commands, for example `/ultra_flow:approve`. Build the stack packs of "Stacks" in waves with the `stack.toml` contract, layered language and framework packs, the project stack with `extends`, `uf new stack`, and `uf pack export` |
| E3 | okf-wiki plugin, tags, and injector | High | L | Implement “Knowledge: OKF tags and the context injector” with a tag dictionary and validation in `okf_reindex.py`, tagging in the write skill, `uf context` over the local OKF knowledge base, conversion of references to OKF, and wiki note migration if needed. Replace the hardcoded path `~/IdeaProjects/wiki` in the read and write skills with a configured path. The analyst reads knowledge during research, and the orchestrator records lessons after the build and after `DIVERGENCE`. Skip these steps if the plugin is absent. Implement provider modules for project, user, Context7, Obsidian and MCP-reachable corporate systems, per-topic priority with overrides in the report, `enforce: true`, provenance, budget reporting, and fail-open with a visible line |
| E12 | Discipline profiles | High | M | Implement “All task types and agent-led setup” with profile packages for `data` (dbt, SQL, Airflow), `analytics` (notebooks and reports), `ui` (impeccable detector, state screenshots, e2e with real input), `architecture` (ADR, C4), and `docs`. Include discovery indicators, default check commands, profile-specific rules, and a B1 counting rule based on each profile's product. Assemble `software` from the principles already described. Add the `infra` profile (Terraform, OpenTofu, shell) |
| E11 | Execution on the native engine | High | L | Implement “Execution on the native engine” with a `Depends:` field in `tasks.md`, workflow script generation for Claude Code, and a Hermes kanban adapter. Start with a spike on hooks inside workflows and the Hermes kanban API. Implement `uf plan-exec`, renderers for Claude Code Workflow, Copilot workflows, dsh workflow, OpenHands WorkflowToolSet, Qwen workflow scripts and Hermes kanban, tier 2 commands `uf next-task` and `uf task-done`, and the tier 3 orchestrator `uf run` |
| E13 | Coexistence and technique integrations | High | L | Implement "Coexistence in a crowded ecosystem": descriptors in `coexist/` for Superpowers, Matt Pocock skills, GSD Core, OpenSpec, ponytail and impeccable; routing at entry through `Skill` and `UserPromptExpansion` hooks; approval with nonce when question-asking frameworks are present; write gating for `NotebookEdit` and MCP edit tools; per-builder scope by commit range; modes `owner` and `gates` per change; the tracker module (`gh`, `glab`, local markdown); the `ponytail`, `ui` and `visual` modules; the coexistence matrix as a release gate |
| E0 | Benchmark | High | M | Run 8-10 tasks with hidden tests across 2-3 repositories, including tasks for the `data`, `analytics`, and `architecture` profiles. Run `claude -p` with plain Claude Code, Superpowers, Matt Pocock skills, GSD Core, and ultra_flow, and ultra_flow with and without ponytail (lines added, B1 decompositions, hidden-test pass rate), plus UI tasks with and without impeccable (automatic approval for the run). Separately run with each principle enabled and disabled. Measure the hidden test pass rate, tokens and cost, time, scope violations, and number of questions asked of the human. Keep the task set identical. Move any principle that fails to improve metrics to the strict group or remove it. Repeat every task at least 5 times, include coexistence runs in `gates` mode next to each competitor and at least three runtimes, and judge the result by "Success criteria" |
| E7 | Multiple runtimes | Medium | L | Build twelve adapters for the fifteen agents in “Supported runtimes”. Run a live test of all three requirements for each agent. Start with the Qwen family (Qwen Code and GigaCode CLI), whose design is already documented in the project notes. ZCode and dsh remain conditional pending live testing. For each runtime, confirm that the `Skill` tool and command expansion are hookable, record how parallel hooks compose, and record which events loop and scheduled prompts fire. Verify each row of the execution table live, starting with the UNVERIFIED cells |

### Supported runtimes

Selection on 2026-12-31 used three signals, GitHub stars, daily token rankings from [OpenRouter Apps](https://openrouter.ai/apps), and hook availability according to each agent's documentation. OpenRouter ranks only applications that route through OpenRouter and send attribution. Agents with their own backends (Cursor, Gemini CLI, Copilot, Antigravity) are therefore absent. Their absence reflects the channel and says nothing about popularity.

A runtime must meet all three requirements before an adapter is built.

1. A hook before a tool call must be able to block the call.
2. The artifact must be verifiable after a subagent returns, either through a post-tool hook or an explicit orchestrator step.
3. A user message hook must receive the text because approval by phrase in chat depends on it.

**The primary gate verifies the artifact independently of call interception.** Hooks inside subagents are unreliable almost everywhere. In OpenCode, `tool.execute.before` failed to fire for subagents (anomalyco/opencode#5894). In Crush, `PreToolUse` skips them. A report for Claude Code says `PreToolUse` and `PostToolUse` do not always fire for subagents. Primary verification therefore uses `git status`, the build, and JUnit XML after the builder returns. Intercepting individual calls provides additional protection. Only Claude Code has a field distinguishing human-typed text from injected text (`source`). Other runtimes cannot combine autonomous mode or a loop with approval by phrase in chat.

| # | Agent | Stars | Daily OpenRouter tokens | Hooks | Adapter family | Status |
|---|---|---|---|---|---|---|
| 1 | Claude Code | 161k | 1.9 trillion (#2) | All four | Claude Code | Full support |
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

Gaps found on 2026-12-31, in the order they will be groomed:

1. **Installation**: groomed on 2026-12-31 (teammate clone, proxies and offline, CI and uninstall, the single entry point).
2. **Updates**: groomed on 2026-12-31 (who decides, check frequency, migrations, runtime updates that break hooks). Deprecation policy remains.
3. **Telemetry**: decided on 2026-12-31: off by default, always; opt-in by the user; deferred.
4. **Trust and security**: groomed on 2026-12-31 (repository trust, pinning and signing).
5. **Failure and recovery**: groomed on 2026-12-31 (failing uf or hooks; stuck, interrupted, cancelled and reverted changes).
6. **Team work**: groomed on 2026-12-31 (approval levels, relaxing rules, parallel changes).
7. **Roles of the delivery process**: groomed on 2026-12-31 (see "Roles of the delivery process"): data engineer, ML engineer, data scientist, manual tester, test automation engineer, product owner, business analyst, designer, markup developer, DevOps and SRE, technical writer, architect; new profiles `ml`, `qa`, `product`; every default customisable.
8. **Performance**: groomed on 2026-12-31 (hook latency, token cost per runtime).
9. **Migration from the current ultra_flow**: decided on 2026-12-31: no migration tool, the rebuild starts from scratch; v1 is only detected and its own `uninstall.sh` named.
10. **User documentation**: groomed on 2026-12-31.
11. **Principles B and T in substance**: groomed on 2026-12-31 (level B independent of stack and runtime, the computed ratchet, default modes of the T groups).
12. **Success criteria**: groomed on 2026-12-31 (see "Success criteria").
13. **Explicit integration with each popular solution after the interview** (owner request, 2026-12-31). The setup interview finds out which solutions the user already works with; uf then integrates with each explicitly instead of only coexisting: it says what uf takes over, what stays with the other solution, which artifacts are shared (plans, specs, tickets, approvals), which commands the user keeps typing, and what to configure on both sides, as part of the readiness plan. To be groomed one solution at a time, each with its own descriptor in `coexist/`, its interview questions, its readiness plan items and a live E13 matrix scenario: GSD Core, OpenSpec, Matt Pocock skills, Superpowers, Spec Kit, BMAD, Kiro specs, Taskmaster, Cline and Roo memory banks, Cursor rules, Aider conventions, and the trackers and wikis named in the interview.
