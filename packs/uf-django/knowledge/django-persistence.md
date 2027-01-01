---
type: Reference
title: "Django ORM and migrations"
topic: django-persistence
version: 2
tags: [django, django6, python, db]
---
# Django ORM and migrations

`AddField` with `default=` sets the default only while migrating, then drops
it from the database. Pods still running the old code insert rows without the
new column and fail on NOT NULL during a rolling deploy. For a constant
default on Django 5.0 or later use `db_default`, which stays in the schema.
For computed values, or older Django, add the column nullable, backfill in
batches, then add the constraint in a later release.
