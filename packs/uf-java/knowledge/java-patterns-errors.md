---
type: Reference
title: "Error handling in Spring Boot"
topic: java-patterns-errors
version: 4
tags: [java, java17, java25, errors, api]
---
# Error handling in Spring Boot

Use RFC 9457 problem details for every error response (Context7: Spring
Framework error responses). The trap is exceptions that bypass the advice:
through Spring Framework 7.0 an exception marked only with `@ResponseStatus`,
or any unexpected exception, skips a `ResponseEntityExceptionHandler` advice
and reaches the container error page, so it leaves the common shape. On 7.0
and earlier, let domain exceptions extend `ErrorResponseException` or map
them in the advice; on 7.1 (Boot 4.2) and later use the opt-in instead of a
catch-all handler (Context7: Spring Framework 7.1 release notes,
`renderUnhandledExceptions`).

Checked 2027-01-01 against [spring-framework#37398](https://github.com/spring-projects/spring-framework/issues/37398),
the [Spring Framework 7.1 release notes](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-7.1-Release-Notes)
and [Spring Boot 4.2 and Framework 7.1 for developers (2026)](https://www.marmo.dev/spring-boot-4-2/).
