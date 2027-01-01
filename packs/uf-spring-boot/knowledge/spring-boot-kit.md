---
type: Reference
title: "Keeping Spring Boot features independent"
topic: spring-boot-kit
version: 1
tags: [java, spring-boot, spring-boot4, code]
---
# Keeping Spring Boot features independent

Start with packages for business capabilities under the application class.
Give shipping a small order lookup interface. Keep the Spring Data JPA
repository and entity inside orders. A second feature that loads the entity
directly can silently acquire a dependency on its lazy associations and
transaction lifetime. For a small CRUD feature, keep the query and its
caller together until another feature needs that boundary.

When a dependency starts crossing packages, protect the boundary with an
ArchUnit test. For example, forbid shipping from importing orders' persistence
package. Introduce a forbidden import once and verify that the rule fails in
the wrapper's test report. A dependency declaration alone proves nothing
about test discovery. Prefer a few rules for actual coupling risks over
prescribing every class name or package depth.

For blocking JPA workloads, default to Spring Web MVC. Consider WebFlux for
many concurrent, slow calls when the entire path can run without blocking.
A blocking repository on the event loop can stall unrelated requests. Before
changing stacks, compare tail latency under the same concurrent load and
database connection limit.

Map a managed entity to a response while the intended data is available.
Use a small explicit projection first. When similar mappings multiply,
MapStruct with unmapped targets treated as errors makes DTO changes visible
at compile time. Still test which fields leave the service, since automatic
name matching can expose a newly added field. Use Lombok selectively on
entities. Including mutable associations in generated equality or logging
can change hash membership or trigger extra queries.

Checked 2027-01-01 against the [Spring Boot 4.0 release (2025)](https://spring.io/blog/2025/11/20/spring-boot-4-0-0-available-now/),
[Boot package layout](https://docs.spring.io/spring-boot/4.0/reference/using/structuring-your-code.html),
[Spring Modulith verification](https://docs.spring.io/spring-modulith/reference/verification.html),
[ArchUnit rules](https://www.archunit.org/userguide/html/000_Index.html),
[Spring's web stack guidance](https://docs.spring.io/spring-framework/reference/web/webflux/new-framework.html),
[MapStruct mapping policies](https://mapstruct.org/documentation/stable/reference/html/)
and [Lombok generated methods](https://projectlombok.org/features/Data).
