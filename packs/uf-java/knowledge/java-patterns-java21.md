---
type: Reference
title: "Virtual threads in services"
topic: java-patterns-java21
version: 4
tags: [java, java21, java25, code, concurrency]
---
# Virtual threads in services

Target JDK 25 LTS before turning virtual threads on, and run a load test
with the JFR pinning event first (Context7: JEP 491, Spring Boot virtual
threads).

The Spring Boot trap: with virtual threads on, thread pool properties stop
applying, so the 200 Tomcat request threads that used to cap database
concurrency are gone and the HikariCP pool becomes the queue. Requests wait up to Hikari's 30 second default and fail with
"Connection is not available". Size `maximum-pool-size` from the database's
capacity across all replicas, lower `connection-timeout` to a few seconds so
overload fails fast, watch `hikaricp.connections.pending`, and bound other
downstream resources with a `Semaphore` rather than a pooled executor. Give
each pod at least two CPUs: a fractional limit leaves one carrier thread.

Checked 2027-01-01 against [InfoQ: Virtual Threads after JDK 24 (2026)](https://www.infoq.com/articles/virtual-threads-after-jdk24/)
and [Spring Boot 4.2 on Java 25: turning on virtual threads (2026)](https://dev.to/lostworldglobal/spring-boot-42-on-java-25-what-actually-changes-when-you-turn-on-virtual-threads-gl2).
