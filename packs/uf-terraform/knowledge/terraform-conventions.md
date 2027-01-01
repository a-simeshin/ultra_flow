---
type: Reference
title: Terraform and OpenTofu module conventions
topic: terraform-conventions
version: 1
tags: [terraform, terraform111, opentofu, opentofu113, code, build]
---
# Terraform and OpenTofu module conventions

Run checks from each affected root module. Follow the runtime pinned by
the project. Review provider constraints alongside the selections and
checksums in `.terraform.lock.hcl`. Commit the lock file with the change
that required it. Keep state, saved plans and the local `.terraform/`
directory out of version control. Consult Context7 for provider APIs at
the selected versions.

For local validation, initialize without the backend, format the changed
files and run `validate`. Use TFLint for module linting, Trivy for
misconfiguration checks and Checkov for policy checks. Review the files
each scanner actually reads, especially for OpenTofu-specific extensions.
If coverage is missing, propose an equivalent project check for approval.
Keep scanner exclusions narrow and document their justification.
