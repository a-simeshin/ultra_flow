---
type: Reference
title: "Testing philosophy"
topic: java-testing-philosophy
version: 2
tags: [java, java17, java25, testing]
---
# Testing philosophy

Make integration tests against real dependencies the primary suite for a Java
service: the production database engine, broker and HTTP stack started in
Testcontainers and wired through Spring Boot service connections. They catch
what mocks cannot (SQL dialect, mappings, migrations, serialization,
transaction boundaries, security filters). The cost is speed and a container
runtime on every developer machine and CI runner; pay it, and keep each test
independent so the suite can still run in parallel.

Keep plain unit tests for pure logic (pricing, parsing, state transitions),
where they are fast and precise without Spring. Use mocks only for
collaborators whose failures are hard to trigger for real (see the Mockito
page), not to stand in for the repository or the broker.

Treat failure and authorization paths as first-class scenarios, not extras:
invalid input, missing resources, conflicting updates, another user's data,
a failing downstream. A happy path alone proves little about a write.

Use coverage as a signal of untested code, not a target. A fixed percentage
rewards assertion-light tests of code that rarely breaks; look at what the
uncovered lines do and test the risky ones. Follow the threshold the team has
configured rather than inventing one.

Keep functional tests free of timing: no duration or throughput assertions and
no bare sleeps. Wait for asynchronous outcomes by polling observable state
with a deadline (Awaitility); measure performance in a separate load test.

Checked 2027-01-01 against [Spring Boot Testcontainers support](https://docs.spring.io/spring-boot/4.0/reference/testing/testcontainers.html),
[Martin Fowler: Test Coverage](https://martinfowler.com/bliki/TestCoverage.html),
[Martin Fowler: Eradicating Non-Determinism in Tests](https://martinfowler.com/articles/nonDeterminism.html)
and [Awaitility usage](https://www.awaitility.org/docs/usage/basics/).
