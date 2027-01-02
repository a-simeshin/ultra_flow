---
name: uf-setup
description: Guide the setup interview and confirm which knowledge sources to use.
---
Run `uf profile next-question` and ask one question at a time in the chosen
language. Save each answer with `uf profile set <key> <value>` and resume.
Ask about language and download sources first. Download nothing before consent.

At `tools.knowledge`, run `uf knowledge detect --json`. Show the detected
sources and ask which to enable, including any missing ones. Ask which vaults
and MCP spaces to use and whether each source is shared or personal. Never
copy credentials or server commands from runtime settings. Record only the
confirmed choices. Inside the initialized project, use `uf config set` for
team sources and add `--user` for personal settings. Adapt these examples
to the answers.

- `uf config set modules.knowledge-mcp.params.id wiki`
- `uf config set modules.knowledge-mcp.params.spaces '["Engineering","Support"]'`
- `uf config set --user modules.knowledge-obsidian.params.vaults '["~/Notes"]'`
- `uf config set --user okf_path ~/wiki`

Use the selected server's existing MCP tool mapping. If it is missing, ask
the team for the mapping. Set the selected module's mode to `warn` if it
was off. For an explicit opt-out, set its mode to `off`, for example
`uf config set --user modules.knowledge-obsidian.mode off`. Ask separately
for network consent at `network.context7`. Use
`uf config set --user network.context7 true` only with consent, or set it
to `false` if declined. Follow any approval prompt and wait for the human.
Verify the values and their layers with `uf config list`. After the interview,
run `uf doctor --plan` and show how to restore any missing source.
