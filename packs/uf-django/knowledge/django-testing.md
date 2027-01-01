---
type: Reference
title: "Django test clients"
topic: django-testing
version: 2
tags: [django, django6, python, testing, integration]
---
# Django test clients

Default to rollback tests (pytest-django `django_db`, or `TestCase`) and test
commit side effects by capturing `on_commit` callbacks with `execute=True`.
That covers emails, Celery enqueues and Django 6 task enqueues without
committing. Use transactional tests (`transaction=True`) only when another
connection or thread must see committed rows, such as a live server or a real
task worker: they flush every table after each test, which is much slower and
wipes data created by data migrations.

Forced login is fine for permission tests but bypasses authentication.
Exercise the real sign-in path at least once, and include anonymous and
forbidden requests for each protected view. The test client skips CSRF checks
by default, so a test of form protection must turn enforcement on.

Point django-stubs at a settings module that imports cleanly in CI: the mypy
plugin loads Django at type-check time, so a settings module that needs
secrets or services crashes the type check.
