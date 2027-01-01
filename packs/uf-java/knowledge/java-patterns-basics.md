---
type: Reference
title: "Java coding conventions"
topic: java-patterns-basics
version: 1
tags: [java, java17, java25, code, api]
---
## 1. No-Nest Rule

Maximum ONE level of nesting inside a function. Extract nested logic to separate methods.

```java
// BAD: Multiple nesting levels
public void process(List<Order> orders) {
    for (Order order : orders) {
        if (order.isValid()) {
            for (Item item : order.getItems()) {
                if (item.getPrice() > 0) {
                    // deep nesting = hard to read
                }
            }
        }
    }
}

// GOOD: Flat, extracted methods
public void process(List<Order> orders) {
    orders.stream()
        .filter(Order::isValid)
        .forEach(this::processOrder);
}

private void processOrder(Order order) {
    order.getItems().stream()
        .filter(item -> item.getPrice() > 0)
        .forEach(this::processItem);
}
```

## 2. Atomic & Readable Code

Each method does ONE thing. Name describes WHAT it does.

```java
// BAD: Does multiple things
public void handleUser(User user) {
    // validates, saves, sends email, logs... 100 lines
}

// GOOD: Single responsibility
public void registerUser(User user) {
    validateUser(user);
    User saved = userRepository.save(user);
    notificationService.sendWelcomeEmail(saved);
}
```

## 3. Fail-Fast Validation

Check inputs FIRST. Use Spring Assert. No deep validation inside logic.

```java
// BAD: Validation mixed with logic
public Order createOrder(String userId, List<Item> items) {
    Order order = new Order();
    if (userId != null && !userId.isEmpty()) {
        order.setUserId(userId);
        if (items != null && !items.isEmpty()) {
            // deep nesting...
        }
    }
    return order;
}

// BAD: Manual if/throw
public Order createOrder(String userId, List<Item> items) {
    if (userId == null || userId.isBlank()) {
        throw new IllegalArgumentException("userId cannot be blank");
    }
    if (items == null || items.isEmpty()) {
        throw new IllegalArgumentException("items cannot be empty");
    }
    return Order.builder().build();
}

// GOOD: Spring Assert: clear and readable
import org.springframework.util.Assert;

public Order createOrder(final String userId, final List<Item> items) {
    Assert.hasText(userId, "userId cannot be blank");
    Assert.notEmpty(items, "items cannot be empty");

    return Order.builder()
        .userId(userId)
        .items(items)
        .build();
}
```

**Spring Assert methods:**
```java
Assert.notNull(obj, "obj cannot be null");           // != null
Assert.hasText(str, "str cannot be blank");          // not null, not empty, not whitespace
Assert.hasLength(str, "str cannot be empty");        // not null, not empty
Assert.notEmpty(collection, "list cannot be empty"); // not null, not empty
Assert.notEmpty(map, "map cannot be empty");         // not null, not empty
Assert.notEmpty(array, "array cannot be empty");     // not null, not empty
Assert.isTrue(condition, "condition must be true");  // boolean check
Assert.state(condition, "invalid state");            // IllegalStateException
```

## 4. No `var` - Explicit Types

Java is not Python. Types improve readability and IDE support.

```java
// BAD: var hides type
var result = service.process(data);
var items = getItems();

// GOOD: Explicit types
ProcessResult result = service.process(data);
List<OrderItem> items = getItems();
```

## 4.1. Always `final`: Immutable by Default

Declare every variable that is never reassigned `final`, including method parameters.

```java
// BAD: It is unclear whether this variable changes later
public String processOrder(Order order, String userId) {
    Order saved = orderRepository.save(order);
    String notification = buildNotification(saved);
    notificationService.send(notification);
    return saved.getId();
    // What if later code contains: order = modifyOrder(order); ???
}

// GOOD: final shows that the variable cannot change
public String processOrder(final Order order, final String userId) {
    final Order saved = orderRepository.save(order);
    final String notification = buildNotification(saved);
    notificationService.send(notification);
    return saved.getId();
}

// GOOD: Lambda parameters are effectively final (compiler checked)
orders.stream()
    .filter(order -> order.isValid())  // order effectively final
    .map(order -> order.getId())
    .toList();
```

**Rule:** Use `final` by default. Refactor code that seems to require reassignment.

```java
// BAD: Mutable variables, break and a global constant
public void processWithRetry(final Request request) {
    Response response = null;  // ❌ Mutable
    int attempt = 0;           // ❌ Mutable

    while (attempt < MAX_RETRY_ATTEMPTS) {  // ❌ Reads an external variable
        attempt++;
        response = client.send(request);
        if (response.isSuccess()) {
            break;  // ❌ break: hard to read
        }
    }
    handleResponse(response);
}

// GOOD: Return the result and leave handling to the caller
/** Execute the request with retries. */
public Optional<Response> executeWithRetry(final Request request, final int maxRetries) {
    for (int attempt = 1; attempt <= maxRetries; attempt++) {
        final Response response = client.send(request);
        if (response.isSuccess()) {
            return Optional.of(response);
        }
        log.warn("Attempt {} of {} failed", attempt, maxRetries);
    }
    return Optional.empty();
}

// The caller decides how to handle the result:
final Optional<Response> response = service.executeWithRetry(request, 3);
if (response.isEmpty()) {
    throw new RetryExhaustedException("Request failed");
}
processResponse(response.get());
```

**Method parameters are ALWAYS final:**
```java
// BAD: A parameter can be reassigned accidentally
public void process(Order order) {
    order = enrichOrder(order);  // Dangerous! This changes the input parameter
    save(order);
}

// GOOD: The compiler prevents reassignment
public void process(final Order order) {
    order = enrichOrder(order);  // ❌ Compilation error!

    final Order enrichedOrder = enrichOrder(order);  // ✅ New variable
    save(enrichedOrder);
}
```

## 5. Lombok Annotations

Use Lombok to reduce boilerplate. More business logic, less noise.

```java
// BAD: Manual boilerplate
public class User {
    private String id;
    private String name;

    public User() {}
    public User(String id, String name) { ... }
    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    // ... 50 more lines
}

// GOOD: Lombok
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class User {
    private String id;
    private String name;
}

// Common Lombok annotations:
@Data           // @Getter + @Setter + @ToString + @EqualsAndHashCode
@Builder        // Builder pattern
@Slf4j          // private static final Logger log = ...
@RequiredArgsConstructor // Constructor for final fields
@Value          // Immutable class (@Getter + final fields + @AllArgsConstructor)
```

## 6. Comments: Concise & Purposeful

No essays. State: WHY, WHERE used, WHAT for. **Javadoc Russian is allowed.**

**Document the following:**
- Classes
- Public methods
- **All class fields** (including private)

```java
// BAD: Too verbose
/**
 * This method is responsible for processing the user data that comes
 * from the external API. It was created because we needed to handle
 * the transformation of data from the legacy format to the new format...
 */
public User processUser(UserDTO dto) { ... }

// BAD: Undocumented fields
@Service
@RequiredArgsConstructor
public class OrderService {
    private final OrderRepository orderRepository;
    private final NotificationService notificationService;
    private final MeterRegistry meterRegistry;
}

// GOOD: Concise and relevant (translated from Russian OK)
/** Convert a UserDTO from an external API into a domain entity User. */
public User processUser(UserDTO dto) { ... }

/**
 * Order processing service.
 * Used by OrderController for REST API.
 */
@Service
@RequiredArgsConstructor
public class OrderService {

    /** Database repository for orders. */
    private final OrderRepository orderRepository;

    /** Notification service (email, push). */
    private final NotificationService notificationService;

    /** Monitoring metrics (Prometheus/Grafana). */
    private final MeterRegistry meterRegistry;

    /** Maximum number of order processing attempts. */
    private static final int MAX_RETRY_ATTEMPTS = 3;

    /** Delay between attempts. */
    private static final Duration RETRY_DELAY = Duration.ofSeconds(5);
}
```

**For Lombok @Data/@Value classes as well:**
```java
/** User data for REST API. */
@Data
@Builder
public class UserDto {

    /** Unique user identifier (UUID). */
    private String id;

    /** Email for authentication and notifications. */
    private String email;

    /** Display name in the UI. */
    private String displayName;

    /** User roles for RBAC. */
    private List<String> roles;
}
```

### Spring Boot Auto-Configuration Comments

For `@ConfigurationProperties` classes, include YAML example with ALL properties:

```java
/**
 * GigaChat API configuration.
 *
 * Example application.yml:
 * ```yaml
 * gigachat:
 *   api:
 *     base-url: https://gigachat.devices.sberbank.ru/api/v1
 *     auth-url: https://ngw.devices.sberbank.ru:9443/api/v2/oauth
 *     scope: GIGACHAT_API_PERS
 *     model: GigaChat
 *     timeout: 30s
 *     max-retries: 3
 *   credentials:
 *     client-id: ${GIGACHAT_CLIENT_ID}
 *     client-secret: ${GIGACHAT_CLIENT_SECRET}
 * ```
 */
@Data
@ConfigurationProperties(prefix = "gigachat")
public class GigaChatProperties {
    private Api api = new Api();
    private Credentials credentials = new Credentials();

    @Data
    public static class Api {
        private String baseUrl = "https://gigachat.devices.sberbank.ru/api/v1";
        private String authUrl = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth";
        private String scope = "GIGACHAT_API_PERS";
        private String model = "GigaChat";
        private Duration timeout = Duration.ofSeconds(30);
        private int maxRetries = 3;
    }

    @Data
    public static class Credentials {
        private String clientId;
        private String clientSecret;
    }
}
```

## 7. No Global State

Static logger is OK. Mutable static state is NOT OK.

```java
// OK: Static logger (immutable)
@Slf4j
public class OrderService {
    // Lombok adds: private static final Logger log = LoggerFactory.getLogger(OrderService.class);
}

// BAD: Mutable global state
public class OrderService {
    private static AtomicInteger counter = new AtomicInteger(0);
    private static List<Order> cache = new ArrayList<>();  // Shared mutable state!

    public void process() {
        counter.incrementAndGet();  // Side effect!
        cache.add(order);           // Mutating global state!
    }
}

// GOOD: Instance state, injected dependencies
@Service
@RequiredArgsConstructor
public class OrderService {
    private final OrderRepository orderRepository;  // Injected
    private final MeterRegistry meterRegistry;      // For metrics

    public void process(Order order) {
        orderRepository.save(order);
        meterRegistry.counter("orders.processed").increment();
    }
}
```

## 8. Code Search with Serena

Before implementing, search existing code patterns using Serena MCP.

```
# If Serena is available, use it for semantic code search:
mcp__serena__search_symbols("OrderService")
mcp__serena__find_references("processOrder")
mcp__serena__get_hover_info("/path/to/File.java", line, column)

# If Serena is disabled:
1. Check MCP server status
2. Enable Serena in settings
3. Retry search

# Fallback to Grep if Serena unavailable:
Grep("class.*Service", type="java")
Grep("@RestController", type="java")
```
