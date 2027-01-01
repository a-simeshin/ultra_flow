---
type: Reference
title: "Modelling data and closed sets in modern Java"
topic: java-patterns-java17
version: 2
tags: [java, java17, java25, code]
---
# Modelling data and closed sets in modern Java

Records are transparent carriers for immutable data, so use them for DTOs,
value objects, events and query projections, and put invariants in the compact
constructor. They are only shallowly immutable: copy collection components
(`List.copyOf`) or a caller can still mutate the record's state. Records cannot be
JPA entities, which must be non-final with a no-argument constructor; keep
entities as classes. Hibernate does accept records as embeddable values.

Model a closed set of values as an enum, not as string constants, and a closed
set of shapes as a sealed interface with record implementations. Switch over
them exhaustively without a `default` branch: when someone adds a constant or
a permitted subtype, every switch that forgot it stops compiling instead of
falling into a silent default. On Java 21 and later, pattern matching for
switch and record patterns make this the idiomatic way to branch on a result
type; on 17 use switch expressions over enums.

Close every `AutoCloseable` with try-with-resources, including streams that
hold files or connections (`Files.lines`, `Files.list`, JDBC result sets);
garbage collection does not release them in time.

Checked 2027-01-01 against [JEP 395: Records](https://openjdk.org/jeps/395),
[JEP 441: Pattern Matching for switch](https://openjdk.org/jeps/441)
the [Hibernate user guide on entity types](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html)
and the [try-with-resources tutorial](https://docs.oracle.com/javase/tutorial/essential/exceptions/tryResourceClose.html).
