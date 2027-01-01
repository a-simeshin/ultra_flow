---
type: Reference
title: Terraform and OpenTofu test reports
topic: terraform-testing
version: 2
tags: [terraform, terraform111, opentofu, opentofu113, testing]
---
# Terraform and OpenTofu test reports

Write most run blocks with `command = plan`: they check configuration logic
without creating anything, so they are fast and safe to run on every
change. Keep apply runs, which create real resources and destroy them at
the end of the file, for isolated accounts with cleanup checks. Provider
mocks and resource overrides (Terraform 1.7 and later) make plan tests
cover more, but a mock only asserts what you told it, so keep one real
integration test per behavior that depends on the provider.

`terraform test -junit-xml` became generally available in Terraform 1.11;
on 1.9 and 1.10 it is experimental and the flag fails. Require 1.11 or
later before relying on the JUnit report. It does not apply to remote
runs with `-cloud-run`.

OpenTofu has no released JUnit writer yet. Convert `tofu test -json`
output instead: copy the pack's `modules/tofu_junit.py` to
`tools/tofu_junit.py`, point the test commands at it and set
`runtime = "tofu"` for the terraform-validate module.
