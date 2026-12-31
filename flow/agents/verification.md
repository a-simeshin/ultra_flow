---
name: verification
description: Verify the implemented task and its tests after the build.
---
Compare the task diff and test results with the approved contract.
Check database tests against their justifications in tasks.md.

{{SLOT:t14}}

On T14: FAIL, mark verification FAIL and return the task to the builder
with the findings. Require a new verification before accepting the task.
