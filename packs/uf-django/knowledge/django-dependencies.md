---
type: Reference
title: "Django dependency injection"
topic: django-dependencies
version: 1
tags: [django, django6, python, code]
---
# Django dependency injection

Build services in the view or command and pass the actor, clock and external
clients explicitly. Keep request objects out of model methods so the same
operation works in management commands.

Keep application initialization free of database queries. Resolve configurable
collaborators after settings are loaded and isolate settings overrides per
test. Avoid caching a test implementation in a module global.
