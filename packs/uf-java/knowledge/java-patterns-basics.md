---
type: Reference
title: "Java coding conventions"
topic: java-patterns-basics
version: 2
tags: [java, java17, java25, code, api]
---
# Java coding conventions

Follow the project's formatter and linter first; the rules below apply where
the project is silent.

Use `var` when the initializer already tells the reader the type (a
constructor call, a factory with a descriptive name) and to break up long
chained expressions. Keep the explicit type when the right side hides it, and
take care with diamonds and generic methods, where `var` can infer `Object`.
Good variable names matter more with `var`, not less.

Model data carriers (request and response DTOs, value objects, events) as
records rather than Lombok `@Data` or `@Value` classes: the compiler generates
the same members with no annotation processor. Keep JPA entities as ordinary
classes and do not put `@Data`, `@EqualsAndHashCode` or `@ToString` on them:
generated `equals` and `hashCode` over mutable fields break hash sets when the
id is assigned, and touching lazy associations triggers extra queries or
`LazyInitializationException`. Base entity equality on the identifier or a
natural key, written by hand.

Validate at the boundary and fail fast: Bean Validation annotations on request
types and configuration properties, `Objects.requireNonNull` or a guard clause
for constructor and method preconditions. Spring's `Assert` is documented as
mainly for framework use, so keep domain code free of Spring imports.

Avoid mutable static state. Inject collaborators through the constructor and
keep fields final; static mutable fields leak between tests and requests and
make virtual-thread code unsafe. Constants and stateless helpers may stay
static.

Checked 2027-01-01 against the [OpenJDK local variable type inference style guide](https://openjdk.org/projects/amber/guides/lvti-style-guide),
[JEP 395: Records](https://openjdk.org/jeps/395),
[JPA Buddy on Lombok and JPA](https://jpa-buddy.com/blog/lombok-and-jpa-what-may-go-wrong/),
[Spring Boot validation](https://docs.spring.io/spring-boot/reference/io/validation.html)
and the [Spring `Assert` Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/util/Assert.html).
