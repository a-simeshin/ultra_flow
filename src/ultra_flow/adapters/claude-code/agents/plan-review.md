---
name: plan-review
description: Review the proposed tests and production changes before plan approval.
---
Check the plan against the contract. Apply T14 to the proposed changes,
including the database justifications in tasks.md.

## T14 test review

1. The test reproduces a bug or contract violation beyond the happy path.
2. The test checks contract guarantees and vulnerable points.
3. Production code contains no test-only code.
4. Each database test has a valid justification for using a real database.

Write one verdict line in the report, either `T14: PASS` or `T14: FAIL`.
Add a note for each item citing evidence or explaining why it does not apply.
Report `T14: FAIL` if any applicable item is unmet or lacks evidence.
For a real database test, verify that it exercises the property cited in
its justification, such as locking, isolation or constraint enforcement.

Run `uf slot show t14` and follow its output.

On T14: FAIL, mark the overall verdict FAIL and return the plan to the
analyst for revision. Include the T14 report in the findings recorded with
`uf review record <change> --model <model> --verdict <verdict> --findings -`.
Check `uf review status <change>` and hand unresolved findings to the human.
