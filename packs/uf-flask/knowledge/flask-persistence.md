---
type: Reference
title: "Flask ORM and migrations"
topic: flask-persistence
version: 3
tags: [flask, flask3, python, db]
---
# Flask ORM and migrations

Choose the persistence stack once per project. Flask-SQLAlchemy plus
Flask-Migrate ties the session to the app context and is the common default,
but Flask-SQLAlchemy's last release is 3.1.1 from September 2023, so some
teams use plain SQLAlchemy 2.0 with a session removed in
`teardown_appcontext` and plain Alembic. Either works; mixing both gives two
sessions with different lifetimes.

Run `flask db upgrade` once per release, before the workers start, not from
the app factory: gunicorn imports the app in every worker, and the workers
race on the same database.
