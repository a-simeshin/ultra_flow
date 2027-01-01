---
type: Reference
title: "ASP.NET Core integration tests"
topic: aspnetcore-testing
version: 3
tags: [csharp, aspnetcore, aspnetcore10, testing, integration]
---
# ASP.NET Core integration tests

uf flags `UseInMemoryDatabase(` (why: Context7 EF Core choosing a testing
strategy). Run data tests against the production engine in a container; the
cost is container start-up time and Docker on the CI runner.

uf flags `BuildServiceProvider(` as text because the ASP0000 analyzer misses
calls inside `IServiceCollection` extension methods. Replace services in the
test host before startup instead.

WebApplicationFactory setup: Context7 ASP.NET Core integration tests.
