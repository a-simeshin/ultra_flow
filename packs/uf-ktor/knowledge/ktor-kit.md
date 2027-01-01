---
type: Reference
title: "Ktor project conventions"
topic: ktor-kit
version: 2
tags: [kotlin, ktor, ktor3, code]
---
# Ktor project conventions

Create one `HttpClient` per upstream service and pass it into the module and
routes as a parameter. Creating a client is expensive (threads, connection
pools), so a client per request wastes resources, and a client built inside a
route or held in a top-level `lazy` property cannot be replaced in tests. The
application owns the clients it creates: close them from an
`ApplicationStopped` subscription so connections are released on shutdown.

Translate exceptions to responses in one place with the StatusPages plugin:
map domain exceptions to status codes and a stable error body, and let
everything else become a 500 without internal details. Routes then throw
instead of building error responses by hand, and every endpoint returns the
same error shape.

Use Netty on the JVM unless there is a reason not to: it supports HTTP/2. Use
CIO when the server targets Kotlin/Native, GraalVM native images or a
lightweight JVM deployment where HTTP/2 is not needed, since CIO is the only
engine for those targets and it does not support HTTP/2.
