---
type: Reference
title: "Java coding conventions"
topic: java-patterns-basics
version: 4
tags: [java, java17, java25, code, api]
---
# Java coding conventions

Follow the project's formatter and linter first; this page covers where
Lombok meets JPA, which neither tool's guide warns about in full.

Model DTOs, value objects and events as records rather than Lombok `@Data` or
`@Value` classes. Never put `@Data`, `@EqualsAndHashCode` or `@ToString` on a
JPA entity: the generated `equals` and `hashCode` include the generated id,
which is the case Hibernate's guide warns about (Context7: Hibernate ORM
implementing equals and hashCode), so a `HashSet` deduplication silently does
nothing and `saveAll` inserts duplicates; the generated `toString` walks lazy
associations and fires queries or `LazyInitializationException`. Use
`@Getter` and `@Setter` on entities and write `equals` and `hashCode` by hand
on a natural key; the trade-off is a few lines per entity against bugs that
pass every unit test.

Checked 2027-01-01 against [@Data on a JPA entity gave us 18,000 duplicate rows (2026)](https://dev.to/kamenivanov/data-on-a-jpa-entity-gave-us-a-false-equals-and-18000-duplicate-rows-18nm).
