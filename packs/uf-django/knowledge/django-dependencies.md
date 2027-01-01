---
type: Reference
title: "Django dependency injection"
topic: django-dependencies
version: 3
tags: [django, django6, python, code]
---
# Django dependency injection

Whether to add a services layer is a real split in the community. The
HackSoft styleguide's default is plain service functions in
`<app>/services.py` with keyword-only arguments for operations that span
models, call external systems or start from several entry points (view,
admin action, command, task), keeping model methods for derived values of
one row. The cost is a module per app and a second place to look for logic.
Follow the project's existing convention.
