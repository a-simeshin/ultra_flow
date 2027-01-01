---
type: Reference
title: "FastAPI dependency injection"
topic: fastapi-dependencies
version: 1
tags: [fastapi, fastapi0100, python, code]
---
# FastAPI dependency injection

Build the dependency graph at the request boundary. Resolve the caller and
tenant before opening a unit of work. Pass the resulting identity and repository
to the service explicitly so workers can call it without an HTTP request.

Keep connection pools in the application lifespan and close request sessions
even on cancellation. Give background work its own session and pass durable
identifiers across the task boundary.
