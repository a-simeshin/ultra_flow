---
type: Reference
title: "ASP.NET Core integration tests"
topic: aspnetcore-testing
version: 1
tags: [csharp, aspnetcore, aspnetcore10, testing, integration]
---
# ASP.NET Core integration tests

Exercise routing, middleware and authorization together through the test
host. Use the project's WebApplicationFactory and TestServer setup to avoid
fixed ports. Override external services in the test host before startup.
Building a second service provider can create independent singleton state.

Cover anonymous, forbidden and authorized requests. Assert status, headers
and the public response body. Use the production database engine in an
isolated test environment when query translation, constraints or transaction
semantics matter. An in-memory substitute can hide failures in those cases.
