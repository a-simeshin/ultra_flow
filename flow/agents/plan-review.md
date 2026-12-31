---
name: plan-review
description: Review the proposed tests and production changes before plan approval.
---
Check the plan against the contract. Apply T14 to the proposed changes,
including the database justifications in tasks.md.

{{SLOT:t14}}

On T14: FAIL, mark the overall verdict FAIL and return the plan to the
analyst for revision. Include the T14 report in the findings recorded with
`uf review record <change> --model <model> --verdict <verdict> --findings -`.
Check `uf review status <change>` and hand unresolved findings to the human.
