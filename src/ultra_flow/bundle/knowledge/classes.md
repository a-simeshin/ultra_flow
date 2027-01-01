---
tags: [classes]
topic: classes
version: "1"
---
# Choose a change class

Start with the files and modules reported by `uf size <change>`. Use the
highest applicable signal and explain the risk in the proposal. Respect
the project floor in `.ultra_flow/classes.toml`.

| Class | Signals | Review and execution |
| --- | --- | --- |
| XS | One or two files in one module, with no public contract change or migration. | Check the local diff and focused tests. The main agent works alone. |
| S | Three files in one module with no public contract change, migration or outside dependency. | Get an independent plan review covering behavior and tests. The main agent builds without subagents. |
| M | More than three files, multiple modules, or a public contract change confined to one module. | Review the plan, visual delta, compatibility and integration tests. Subagents are optional. Only independent tasks with disjoint files may run in parallel, in isolation. |
| L | A migration, a public contract change spanning modules, or a rollout that depends on another team. | Review dependencies, rollout and rollback with the affected teams. Split the parent into changes of class M or smaller before building. |

B1 limits the entire change to 200 production lines by default. Split any
change that exceeds that limit, even an XS change. Class rules cannot raise B1.
