---
type: Reference
title: "Testing philosophy"
topic: java-testing-philosophy
version: 1
tags: [java, java17, java25, testing]
---
## Testing philosophy

```
┌────────────────────────────────────────────────────────────────────────┐
│           REAL INTEGRATION TESTS                                       │
│         (HTTP, Kafka, JDBC with Testcontainers)                        │
│                                                                        │
│    → Primary suite for common scenarios                                │
│    → Stable feedback during agent development                          │
│    → Catch real bugs                                                   │
└────────────────────────────────────────────────────────────────────────┘
                            +
┌────────────────────────────────────────────────────────────────────────┐
│              UNIT TESTS WITH MOCKS                                     │
│            (Mockito, edge cases)                                       │
│                                                                        │
│    → Bring coverage up to 80/80 JaCoCo                                 │
│    → Edge cases that are hard to reproduce                             │
│    → Fast feedback loop                                                │
└────────────────────────────────────────────────────────────────────────┘
```

## Integration testing guidelines

### 1. Research real uses of the API

For **medium/hard** features, **understand how callers will use the API**:

```
Typical code (CRUD, REST)?
  → Use standard test suites (see below)

Unusual code (integrations, complex logic)?
  → Context7: find library documentation and test examples
  → Identify real usage scenarios
```

**Example of integrating with Kafka**
```bash
# For unusual code, look up testing guidance in Context7
mcp__context7__resolve-library-id(libraryName="spring-kafka", query="testing")
mcp__context7__query-docs(libraryId="...", query="integration test consumer producer")
```

**Goal:** Design tests that reflect real usage beyond basic code coverage.

### 2. Scenario priority

```
┌────────────────────────────────────────────────────────────────────────┐
│  1. POSITIVE SCENARIOS (first!)                                        │
│     → Happy path: valid request → successful response                  │
│     → The main business flow works                                     │
└────────────────────────────────────────────────────────────────────────┘
                            ↓
┌────────────────────────────────────────────────────────────────────────┐
│  2. CRITICAL FAILURE CASES                                             │
│     → 404: resource not found                                          │
│     → 400: invalid data (empty ID, null)                               │
│     → 409: business rule conflict                                      │
│     → 401/403: unauthorized/forbidden (if using auth)                  │
└────────────────────────────────────────────────────────────────────────┘
                            ↓
┌────────────────────────────────────────────────────────────────────────┐
│  3. EDGE CASES (unit tests with mocks)                                 │
│     → Boundary values                                                  │
│     → Concurrent updates                                               │
│     → Retry logic                                                      │
└────────────────────────────────────────────────────────────────────────┘
```

### 3. What to exclude from integration tests

```java
// ❌ Avoid performance benchmarks
@Test
void createOrder_performanceTest() {
    long start = System.currentTimeMillis();
    for (int i = 0; i < 1000; i++) {
        orderService.createOrder(request);
    }
    long duration = System.currentTimeMillis() - start;
    assertThat(duration).isLessThan(5000);  // ❌ Flaky!
}

// ❌ Do not test throughput
@Test
void api_shouldHandle100RequestsPerSecond() { ... }  // ❌ For JMeter/Gatling

// ✅ Test functionality independently of speed
@Test
void createOrder_withValidRequest_returns201() {
    // given
    final CreateOrderRequest request = createValidRequest();

    // when
    final ResponseEntity<Order> response = restTemplate.postForEntity(
        "/api/orders", request, Order.class);

    // then
    assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
}
```
