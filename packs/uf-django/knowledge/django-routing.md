---
type: Reference
title: "Django routing"
topic: django-routing
version: 2
tags: [django, django6, python, api, http]
---
# Django routing

Scope object access through the queryset, not through a check after the
fetch. Override `get_queryset` (class-based views, DRF viewsets) or pass a
scoped queryset or related manager to `get_object_or_404`, so detail, update
and delete routes all inherit the same tenant or owner filter. A permission
check after `get_object` is easy to forget on one route and reveals that the
object exists.

Default to 404, not 403, for an object outside the caller's scope, so IDs
cannot be probed. Return 403 only when the caller may know the object exists
but may not act on it.

Test it per route: create an object for another tenant and assert 404 on
every detail, update and delete URL. A tenant-filtering default manager looks
simpler, but it also applies in admin, migrations and related lookups, where
the current tenant is unknown; prefer explicit scoped querysets unless the
project already uses a tenancy library.
