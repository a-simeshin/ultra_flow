---
type: Reference
title: "Django dependency injection"
topic: django-dependencies
version: 2
tags: [django, django6, python, code]
---
# Django dependency injection

Default to plain service functions with keyword-only arguments for any
operation that spans several models, calls an external system or is started
from more than one entry point (view, admin action, management command, task).
Views and tasks then stay thin and pass the actor and identifiers in. Keep
model methods for derived values of a single row. The trade-off: a services
layer adds a module per app, and the community still splits on it, so follow
the project's existing convention when it has one.

Resolve swappable collaborators (payment client, mailer, clock) from a setting
at call time, not at import. A backend cached in a module global survives
`override_settings`, so a test silently talks to the real one; if you must
cache, clear it from a `setting_changed` receiver.

Keep `AppConfig.ready()` to signal and check registration. It runs for every
management command, including `test`, so a query there hits whatever database
the settings point to, and Django warns about it.

With Django 6 tasks or Celery, enqueue after commit and pass primary keys, not
model instances: arguments must survive JSON, and the worker must load the row
it can actually see.
