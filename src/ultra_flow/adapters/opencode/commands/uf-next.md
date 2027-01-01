---
description: Show what to do next for an ultra_flow change
---
Run `uf next` with the change name if supplied. Show the output verbatim at
the end of your answer.

Before requesting approval, the analyst must run
`uf context --tags classes,decomposition --json` and use the selected
recommendations. In `proposal.md`, write a standalone line in the form
`Class: <X> (<reason>, see <page id>)`. Cite the selected class page by
its filename, for example `Class: M (public API change, see classes.md)`.

At change handoff, the analyst must show the `Principles:` line from
`uf approve --request <change>` verbatim in the final Next block.

Use the knowledge skill during analyst research, when preparing each builder
prompt, and after the build, DIVERGENCE or a human correction. Include any
pending lesson proposal and provider warnings in the Next block immediately
after the verbatim output.
