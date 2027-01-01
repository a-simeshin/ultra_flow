---
type: Reference
title: "FastAPI routing"
topic: fastapi-routing
version: 2
tags: [fastapi, fastapi0100, python, api, http]
---
# FastAPI routing

Declare a separate Pydantic response model for every public endpoint, never
the ORM or SQLModel table class. Returning the table model means a new column
becomes part of the API the moment it is added. The cost is more model
classes per resource; a shared base class keeps the duplication small.

Put the version prefix only where the router is included, so one resource
cannot publish under two versions.

Commit the generated OpenAPI schema and compare it in CI (a snapshot test, or
a breaking-change diff tool such as oasdiff). An accidental field, a route
registered twice or a removed parameter then shows up in review instead of in
a client.
