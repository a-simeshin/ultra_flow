---
type: Reference
title: "External API tests with WireMock"
topic: java-testing-wiremock
version: 2
tags: [java, java17, java25, testing, http, mocking]
---
# External API tests with WireMock

Stub third-party HTTP APIs with WireMock and let the rest of the stack stay
real. In Spring Boot tests use WireMock's official Spring Boot integration
(`@EnableWireMock`): it starts the server on a random port and publishes the
base URL as a Spring property, so the client's base URL binds to it in the
test configuration. A fixed port collides when test classes run in parallel
and forces a hardcoded URL in the client.

Cover what the integration actually has to survive, not only the 200 case:
an upstream 5xx mapped to your own 502, an upstream timeout mapped to 504, a
malformed body, and retries that stop when they should. For the timeout case,
set a short client timeout in the test profile and a stub delay just above it,
so the test takes a fraction of a second instead of the production timeout.

Check the outbound request as well as your response: verify the method, path,
headers that carry credentials or idempotency keys, and the request body. A
stub that matches any request hides a client that sends the wrong payload.

When the provider publishes an OpenAPI description or recordings, derive the
stubs from them and refresh them when the provider changes, otherwise the
stubs drift into a fiction the real API no longer honours.

Checked 2027-01-01 against [WireMock Spring Boot integration](https://wiremock.org/docs/spring-boot/),
[WireMock fault simulation](https://wiremock.org/docs/simulating-faults/)
and [WireMock record and playback](https://wiremock.org/docs/record-playback/).
