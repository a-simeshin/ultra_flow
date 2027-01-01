---
type: Reference
title: "Testing philosophy"
topic: java-testing-philosophy
version: 3
tags: [java, java17, java25, testing]
---
# Testing philosophy

Make integration tests on real dependencies the primary suite for a Java
service (see the integration page) and keep plain unit tests for pure logic
such as pricing or parsing. The cost is speed and a container runtime on
every machine; pay it.

Mock only collaborators whose behaviour is hard to provoke for real: an
outbound client that must fail, a clock. A mocked repository cannot show that
a query filters by owner or that a constraint rejects a duplicate, so a
repository replaced with `@MockitoBean` is a gap in persistence coverage.
Assert state (the row, the event), not call counts.

Authorization is a first-class scenario: for each write, a different
authenticated user with the same role must be denied and the resource read
back unchanged. Follow the coverage threshold the team configured rather than
inventing one.

Checked 2027-01-01 against [spring-testing-skills: Testcontainers for JPA tests](https://github.com/spring-ai-community/spring-testing-skills/blob/main/skills/spring-jpa-testing/references/testcontainers.md)
and [OWASP API1:2023 Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization).
