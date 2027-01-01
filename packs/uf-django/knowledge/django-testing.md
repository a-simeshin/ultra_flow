---
type: Reference
title: "Django test clients"
topic: django-testing
version: 1
tags: [django, django6, python, testing, integration]
---
# Django test clients

Configure pytest-django with test settings and run requests through the URL
configuration and middleware. Request database access only for tests that
need it. Use transaction-aware tests when observing commit effects.

Forced login is useful for permission tests but bypasses authentication.
Exercise the real sign-in path separately and include anonymous and forbidden
requests. Enable CSRF enforcement for tests of browser form protection.
Point django-stubs at compatible settings so mypy can load the same models.
