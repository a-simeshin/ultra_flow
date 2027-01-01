---
type: Reference
title: "Flask ORM and migrations"
topic: flask-persistence
version: 1
tags: [flask, flask3, python, db]
---
# Flask ORM and migrations

When using Flask-SQLAlchemy, keep session ownership within the application
context. Commit a business operation once and roll back failed writes before
reusing the session. Avoid creating tables while importing the application.

Run the migration tool against the same factory and configuration as the
service. Verify the target database before upgrading and test the revision
on existing rows as well as an empty database.
