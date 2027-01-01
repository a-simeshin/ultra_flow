---
type: Reference
title: "FastAPI ORM and migrations"
topic: fastapi-persistence
version: 2
tags: [fastapi, fastapi0100, python, db]
---
# FastAPI ORM and migrations

Never run `alembic upgrade head` (or `create_all`, or seeding) in the
lifespan or at import. Every uvicorn or gunicorn worker runs it, the workers
race on an empty database, one dies on a duplicate type or key, and uvicorn
can take the whole app down with it. Default: run the upgrade once in the
container entrypoint before the server forks its workers. With several
replicas that still races, so take a database advisory lock around the
upgrade or run it as a separate release job.
