---
type: Reference
title: "Django routing"
topic: django-routing
version: 3
tags: [django, django6, python, api, http]
---
# Django routing

Scope object access in the lookup, not in a check after the fetch: override
`get_queryset` or pass a scoped queryset to `get_object_or_404`, so detail,
update and delete inherit the same owner or tenant filter. An object outside
the caller's scope then returns 404, which does not reveal that it exists.
Test each detail, update and delete URL with another tenant's object.

A tenant-filtering default manager (for example django-scopes) catches a
forgotten filter, but it is also active in admin, shell and data migrations,
which then need explicit scoping. Prefer explicit scoped querysets unless the
project already uses such a library.
