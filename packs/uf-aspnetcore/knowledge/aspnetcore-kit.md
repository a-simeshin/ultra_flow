---
type: Reference
title: "ASP.NET Core request boundaries"
topic: aspnetcore-kit
version: 1
tags: [csharp, aspnetcore, aspnetcore10, http]
---
# ASP.NET Core request boundaries

Confirm the Web SDK or the ASP.NET Core framework reference in the project
file. Worker services also use appsettings.json. Check the path mapping
before applying web conventions. Resolve package versions from the project
and use Context7 for the corresponding APIs.

Follow the application's choice of Minimal APIs or MVC controllers. Keep
authorization policies and exception handling consistent across endpoints.
Validate configuration at startup and keep secrets out of logs and settings
files. Preserve existing response header values when adding another value.

Keep EF Core work within the request scope. Pass cancellation through database
and outbound HTTP operations. Give background jobs their own scope and
avoid retaining request state after the response completes.
