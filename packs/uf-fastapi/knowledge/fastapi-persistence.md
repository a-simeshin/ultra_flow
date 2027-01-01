---
type: Reference
title: "FastAPI ORM and migrations"
topic: fastapi-persistence
version: 1
tags: [fastapi, fastapi0100, python, db]
---
# FastAPI ORM and migrations

Use the project's ORM and migration tool. For SQLAlchemy projects, keep one
session per unit of work and load relationships needed by the response before
the session closes. Test the list endpoint with several records to expose
queries that grow with the number of rows.

Review generated Alembic revisions for destructive rename guesses. Run upgrades
as a deployment step once, outside worker startup. Exercise the upgrade on
a database containing rows from the previous release.
