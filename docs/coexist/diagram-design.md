# Diagram Design

[Diagram Design](https://github.com/cathrynlavery/diagram-design) draws the visual delta of a change, and the human approves that picture together with the plan. This page covers what uf expects from the plugin and what happens without it. It was checked against version 2.6.187 on 2027-01-01.

## The visual delta

A change whose design has structure (new components, a changed flow, a new state) carries `openspec/changes/<name>/visual.html`. The analyst draws it with `/diagram-design:diagram-design` during grooming and exports a PNG for the pull request with `/diagram-design:export-diagram openspec/changes/<name>/visual.html --png-only`. Product UI mockups are not drawn here: they belong to impeccable.

The `visual` module (default mode `block`) runs when approval is requested and again at change end. It finds the plugin's `scripts/` folder, preferring a project copy under `.claude/skills/diagram-design/` or `.agents/skills/diagram-design/` and falling back to the newest version in the Claude Code plugin cache (`$CLAUDE_CONFIG_DIR`, else `~/.claude`). It then runs `self_check.py` and `verify_geometry.py` on `visual.html`. Each of them exits 1 on a finding. Any finding stops the approval request and lists the checker output. In `warn` mode the request goes through and the findings are only reported.

## The approval hash

The approval hash covers the bytes of `visual.html`, with line endings normalised to LF. An edit to the picture after approval voids the approval (`uf check` answers `visual.html changed after approval`), just like an edit to the plan.

## Style

Diagram Design stops at its first-run style gate in a project whose style guide is still the shipped default. To keep grooming moving, setup records the style in the proposal:

- if the project has a valid `.diagram-design` marker (`profile: <slug>`), the saved profile it names;
- otherwise `visual.style = "default"`.

Writing `profile: default` (or a saved profile) into `.diagram-design` makes the plugin skip the gate as well.

## Without Diagram Design

When the plugin is not installed, the analyst puts a Mermaid block (a line that opens with three backticks and the word `mermaid`) into `design.md`. The approval record marks the visual `unchecked (Mermaid fallback in design.md)`. A `visual.html` without the checkers is recorded as `unchecked (diagram-design is not installed)`. In both cases the picture is still part of what the human approves, but no geometry check ran.
