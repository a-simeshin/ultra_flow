---
type: Reference
title: "ASP.NET Core request boundaries"
topic: aspnetcore-kit
version: 2
tags: [csharp, aspnetcore, aspnetcore10, http]
---
# ASP.NET Core request boundaries

Validate options when the host starts, not when they are first read. Bind each
options class with `ValidateDataAnnotations` (or an `IValidateOptions`
implementation) and `ValidateOnStart`. Without it, a missing connection string
or a bad URL passes deployment and health checks and fails on the first
request that reads the setting.

Handle errors centrally with `AddProblemDetails`, `UseExceptionHandler` and
`IExceptionHandler` implementations that map known exceptions to status
codes. Every endpoint then returns the same problem details body and no stack
trace leaves the server. A handler that returns `true` must write the whole
response, status code included; otherwise the client gets a 404. Handlers run
in registration order, so register the specific ones first.

Flow the request's cancellation token into EF Core queries and outbound HTTP
calls (Minimal APIs bind it as a `CancellationToken` parameter), so an
aborted request stops its database and network work.

Keep `DbContext` and other scoped services inside a scope. A hosted service is
a singleton and has no scope: create one with `IServiceScopeFactory` for each
unit of work. A `DbContext` is meant for one short unit of work and is not
thread safe; one captured in a singleton is used concurrently and keeps
tracking entities for the life of the process. Do not keep `HttpContext` or
`IHttpContextAccessor.HttpContext` beyond the request: it is not thread safe
and is null outside the request flow. Copy the values a background job needs
(not references to request collections) before handing work off.
