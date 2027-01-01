---
type: Reference
title: "Java 21 features"
topic: java-patterns-java21
version: 1
tags: [java, java21, java25, code, concurrency]
---
# Java 21 features

## 16. Pattern Matching in Switch ⚠️ Java 21

Full pattern matching with exhaustiveness check.

```java
// Java 21: Pattern matching + record patterns
public String handleResult(Result<Order> result) {
    return switch (result) {
        case Success<Order>(Order order) -> "Order created: " + order.id();
        case Failure<Order>(String msg, Throwable cause) -> {
            log.error("Error: {}", msg, cause);
            yield "Error: " + msg;
        }
    };  // The compiler checks ALL cases!
}

// Guard clauses in switch
public String describeNumber(Object obj) {
    return switch (obj) {
        case Integer i when i > 0 -> "Positive: " + i;
        case Integer i when i < 0 -> "Negative: " + i;
        case Integer i -> "Zero";
        case null -> "null";
        default -> "Not a number";
    };
}
```

## 17. Virtual Threads ⚠️ Java 21

Lightweight threads for I/O-bound tasks.

```java
// Spring Boot 3.2+: application.yml
// spring.threads.virtual.enabled: true

// Programmatically
ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor();

List<CompletableFuture<Response>> futures = requests.stream()
    .map(request -> CompletableFuture.supplyAsync(
        () -> httpClient.send(request),
        executor
    ))
    .toList();

List<Response> responses = futures.stream()
    .map(CompletableFuture::join)
    .toList();
```

## 18. Sequenced Collections ⚠️ Java 21

Common API for first and last elements.

```java
// Java 21: New collection methods
List<String> list = new ArrayList<>(List.of("a", "b", "c"));

String first = list.getFirst();      // "a"
String last = list.getLast();        // "c"
list.addFirst("start");              // ["start", "a", "b", "c"]
list.addLast("end");                 // ["start", "a", "b", "c", "end"]

List<String> reversed = list.reversed();  // View, not a copy
```
