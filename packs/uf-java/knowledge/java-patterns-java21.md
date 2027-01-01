---
type: Reference
title: "Virtual threads in services"
topic: java-patterns-java21
version: 2
tags: [java, java21, java25, code, concurrency]
---
# Virtual threads in services

For request-per-thread services that spend most of their time waiting on I/O
(Spring MVC with JDBC or HTTP clients), turn on virtual threads and keep the
code plain and blocking. Do not wrap blocking calls in `CompletableFuture`
chains: one task per virtual thread is the point. Spring Boot switches to
virtual threads with one property, after which its thread pool size settings
no longer apply. Prefer JDK 24 or later (25 is the current LTS): since JEP 491 a
`synchronized` block no longer pins the carrier thread, which removed the main
reason rollouts stalled on 21.

The ceiling moves from the thread pool to downstream resources. Connection
pools, rate limits and the services you call now see far more concurrent
callers, so bound concurrency explicitly with a `Semaphore` or the pool size,
never by pooling virtual threads. Create a new virtual thread per task and
close a virtual-thread executor with try-with-resources.

Audit `ThreadLocal` use before the switch: caches held in thread locals stop
caching because each task gets a fresh thread, and millions of threads
multiply their memory. Pinning still happens when native code calls back into
blocking Java; watch the JFR `jdk.VirtualThreadPinned` event during rollout.

CPU-bound work gains nothing from virtual threads; keep it on a bounded
platform pool.

Checked 2027-01-01 against [JEP 444: Virtual Threads](https://openjdk.org/jeps/444),
[JEP 491](https://openjdk.org/jeps/491),
[InfoQ: Virtual Threads after JDK 24](https://www.infoq.com/articles/virtual-threads-after-jdk24/)
[Spring Boot virtual threads](https://docs.spring.io/spring-boot/reference/features/spring-application.html),
[Spring Boot task execution](https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html)
and the [Oracle Java SE support roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html).
