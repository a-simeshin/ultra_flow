---
type: Reference
title: "FastAPI test clients"
topic: fastapi-testing
version: 1
tags: [fastapi, fastapi0100, python, testing, integration]
---
# FastAPI test clients

Run the in-process client inside the application lifespan when startup creates
resources. Test the assembled router and middleware. Appending routes in the
test can hide a missing router registration.

Scope dependency overrides to one test and restore the previous mapping on
failure. Check malformed input, denied access and a successful response.
Verify that rejected requests leave the database unchanged. For async tests,
keep the client and database resources on the same event loop.
