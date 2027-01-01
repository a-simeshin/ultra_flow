---
type: Reference
title: Terraform and OpenTofu checks and test reports
topic: terraform-testing
version: 3
tags: [terraform, terraform111, opentofu, opentofu113, testing, build]
---
# Terraform and OpenTofu checks and test reports

Write most run blocks with `command = plan`: fast and safe on every change.
Keep apply runs for isolated accounts. Provider mocks widen plan tests, but
a mock only asserts what you told it, so keep one real integration test per
behavior that depends on the provider.

`terraform test -junit-xml` is generally available from Terraform 1.11 and
fails as an unknown flag before it; it does not cover `-cloud-run`.
OpenTofu has no released JUnit writer (1.13.14; PR 4760 is still open):
copy the pack's `modules/tofu_junit.py` to `tools/tofu_junit.py`, point the
test commands at it and set `runtime = "tofu"` for terraform-validate.

tfsec is folded into Trivy, so run Trivy and not both. Trivy parses `.tf`
and `.tofu` files of a module together (issue 11192, open), while each tool
loads only one of two same-named files: in a module with `.tofu`
overrides, check that a finding comes from the file the runtime applies.
