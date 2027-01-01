---
type: Reference
title: "FastAPI dependency injection"
topic: fastapi-dependencies
version: 2
tags: [fastapi, fastapi0100, python, code]
---
# FastAPI dependency injection

Create engines, pools and clients in the lifespan and hand them to requests
through dependencies. Yield the database session from a dependency, and keep
services free of `Request` so a worker or CLI can call them with a session and
an identity of its own.

Since FastAPI 0.118 the exit code of a yield dependency runs after the response
is sent, so a streaming response can still use the session. The cost is that
the connection stays checked out for the whole stream. Since 0.121 a
dependency can declare `scope="function"` to close before the response. Default
to the request scope; choose the function scope for sessions behind long or
streaming responses that do not read the database while streaming. Pin the
minimum FastAPI version when the code relies on either behavior.

Never hand the request session or ORM objects to `BackgroundTasks` or a queue.
Pass identifiers and let the background code open its own session, because
the request session may already be closed or in use.
