---
type: Reference
title: Terraform and OpenTofu test reports
topic: terraform-testing
version: 1
tags: [terraform, terraform19, opentofu, opentofu113, testing]
---
# Terraform and OpenTofu test reports

Use plan runs for assertions about configuration. Exercise public outputs
with deterministic inputs. Reserve apply runs for isolated environments
with explicit cleanup checks. Review provider mocks and resource overrides
for behavior that requires a real integration test.

Terraform 1.9 and later can write JUnit directly. Both checks run the
suite because a shared module change can affect several test files.

For OpenTofu 1.13, copy the pack's `modules/tofu_junit.py` to
`tools/tofu_junit.py` in the project. Set the test, fast and full commands
to `python tools/tofu_junit.py` and retain `junit = true`. The script runs
`tofu test -json` and writes `junit.xml`. Use `tofu` for initialization,
formatting and validation too. Set `runtime = "tofu"` under
`[modules.terraform-validate.params]` to run `tofu validate -no-color`.
