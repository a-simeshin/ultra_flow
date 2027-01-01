---
type: Reference
title: "Error handling in Spring Boot"
topic: java-patterns-errors
version: 2
tags: [java, java17, java25, errors, api]
---
# Error handling in Spring Boot

Return RFC 9457 problem details (`application/problem+json`) for every error
response instead of a home-grown error record. Spring MVC's own exceptions
already render that way once one `@RestControllerAdvice` extends
`ResponseEntityExceptionHandler`, so clients see one error shape for
validation failures, unsupported media types and domain errors alike.

Services throw domain exceptions (not found, conflict, rule violated) and
controllers carry no try/catch. Map the domain exceptions in that single
advice to `ProblemDetail` with a stable `type` URI and extra properties the
client can act on, or let an exception extend `ErrorResponseException` when it
owns its HTTP status. Through Spring Framework 7.0 an exception marked only
with `@ResponseStatus` skips that advice and goes to the container error page,
so it falls out of the common shape. Framework 7.1 adds an opt-in resolver
option that renders every exception left unhandled as a problem detail (500
without detail for unexpected ones); turn it on when the project is on 7.1 or
later rather than writing a catch-all handler.

Reserve 4xx for failures the client caused and can fix: validation of the
request, a missing resource, a state conflict. Do not map broad JDK exceptions
such as `IllegalArgumentException` to 400: they usually signal a programming
error. Unexpected exceptions become a 500 with a generic detail; log the cause
with a correlation id and never echo the exception message, which leaks
internals.

Errors raised in the Spring Security filter chain (401, 403) happen before the
controller advice runs; configure the entry point and access denied handler to
emit the same problem detail shape.

Checked 2027-01-01 against [Spring Framework error responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html),
[spring-framework#37398](https://github.com/spring-projects/spring-framework/issues/37398)
and [Spring Security exception handling](https://docs.spring.io/spring-security/reference/servlet/architecture.html).
