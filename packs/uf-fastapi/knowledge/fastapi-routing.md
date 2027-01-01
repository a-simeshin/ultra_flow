---
type: Reference
title: "FastAPI routing"
topic: fastapi-routing
version: 3
tags: [fastapi, fastapi0100, python, api, http]
---
# FastAPI routing

Commit the generated OpenAPI schema and check it in CI with a breaking-change
diff (oasdiff `breaking`, which has a GitHub Action) or at least a snapshot
test. FastAPI derives the schema from code, so an extra response field, a
route registered twice or a removed parameter is otherwise invisible in
review. The cost is a schema file to regenerate on every intended change.
