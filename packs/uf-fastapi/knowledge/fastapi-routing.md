---
type: Reference
title: "FastAPI routing"
topic: fastapi-routing
version: 1
tags: [fastapi, fastapi0100, python, api, http]
---
# FastAPI routing

Group routes by resource and mount each router once in the application factory.
Keep the version prefix at the mount point so a resource cannot accidentally
publish routes under two versions. Put fixed paths before overlapping parameter
paths and test both, especially pairs such as a current user and a user by ID.

Validate input at the HTTP boundary and define a public response shape. A new
database column must never silently become part of the response.
