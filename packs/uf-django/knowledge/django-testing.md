---
type: Reference
title: "Django test clients"
topic: django-testing
version: 4
tags: [django, django6, python, testing, integration]
---
# Django test clients

Test commit side effects (emails, Celery or Django 6 task enqueues) inside a
rollback test with `captureOnCommitCallbacks(execute=True)`; keep
`transaction=True` for tests where another connection or thread must see
committed rows (Context7: django TransactionTestCase). A `transaction=True`
copied in to fix one test is a common cause of slow suites.

uf's `django-mypy` check runs mypy on changed files with the project's
config. With the django-stubs plugin there, mypy imports the settings module
named by `django_settings_module` (or `DJANGO_SETTINGS_MODULE`). Point it at
a settings module that imports without secrets or services, or every task
ends with an import traceback instead of type errors.
