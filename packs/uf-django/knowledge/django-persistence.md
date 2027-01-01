---
type: Reference
title: "Django ORM and migrations"
topic: django-persistence
version: 1
tags: [django, django6, python, db]
---
# Django ORM and migrations

Check query counts on list views with multiple parents and related rows.
Load single-valued relations in the main query and prefetch collections when
appropriate. Dispatch work that depends on a write only after commit.

Commit model changes with their migrations. Use historical models in data
migrations and the migration's database alias. For a required column, add it
as nullable, backfill existing rows, then enforce the constraint. Test upgrades
from the previous schema with representative data.
