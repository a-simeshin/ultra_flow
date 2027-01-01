---
type: Reference
title: "HTTP integration tests"
topic: java-testing-http
version: 2
tags: [java, java17, java25, testing, http, api]
---
# HTTP integration tests

On Spring Boot 4 drive endpoints with `RestTestClient`. `TestRestTemplate` is
no longer injected by `@SpringBootTest` in 4.0 and is deprecated in 4.2, so
new tests should not start on it. The same client runs against MockMvc for
fast tests without a server or against the real server on a random port when
the test needs the servlet container, filters or TLS; choose the live server
only when that difference matters.

For a write endpoint, assert three things in one test: the status, the
response body (including the problem detail on errors) and the effect in the
database, read back through the repository or SQL. A 201 with an unchanged
table is a failure the status alone would miss.

Send the request as a real client would, through the security filter chain,
and cover the denial paths: no credentials, and a different authenticated
user with the same role touching someone else's resource. Check both the
status and that the resource is unchanged.

Checked 2027-01-01 against the [Spring Boot 4.2 release notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes),
the [Spring Boot 4.0 migration guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide),
[OWASP API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/)
and [Spring Framework RestTestClient](https://docs.spring.io/spring-framework/reference/testing/resttestclient.html).
