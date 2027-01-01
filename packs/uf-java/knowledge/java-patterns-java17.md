---
type: Reference
title: "Modern Java Features (17+)"
topic: java-patterns-java17
version: 1
tags: [java, java17, java25, code]
---
# Modern Java Features (17+)

## 9. Records: Immutable Data Classes

Use records for DTOs and value objects. They replace Lombok @Value.

```java
// GOOD: Record for DTO
/** Order data for REST API. */
public record OrderDto(
    String id,
    String customerId,
    List<ItemDto> items,
    BigDecimal total
) {
    // Compact constructor for validation (fail-fast!)
    public OrderDto {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id cannot be blank");
        }
        if (items == null) {
            items = List.of();
        }
    }
}

// Usage:
OrderDto order = new OrderDto("123", "customer-1", items, total);
String id = order.id();  // Accessor without get-prefix
```

## 10. Pattern Matching for instanceof

Removes the explicit cast after instanceof.

```java
// BAD: Old style with cast
public String describe(Object obj) {
    if (obj instanceof String) {
        String str = (String) obj;  // Redundant cast
        return "String length: " + str.length();
    }
    return "Unknown";
}

// GOOD: Pattern matching (Java 16+)
public String describe(Object obj) {
    if (obj instanceof String str) {
        return "String length: " + str.length();
    }
    if (obj instanceof List<?> list) {
        return "List size: " + list.size();
    }
    return "Unknown: " + obj.getClass().getSimpleName();
}
```

## 11. Switch Expressions

Expression instead of a statement. Returns a value.

```java
// BAD: Switch statement with break
public String getDayType(DayOfWeek day) {
    String result;
    switch (day) {
        case MONDAY:
        case TUESDAY:
        case WEDNESDAY:
        case THURSDAY:
        case FRIDAY:
            result = "Weekday";
            break;
        case SATURDAY:
        case SUNDAY:
            result = "Weekend";
            break;
        default:
            result = "Unknown";
    }
    return result;
}

// GOOD: Switch expression (Java 14+)
public String getDayType(DayOfWeek day) {
    return switch (day) {
        case MONDAY, TUESDAY, WEDNESDAY, THURSDAY, FRIDAY -> "Weekday";
        case SATURDAY, SUNDAY -> "Weekend";
    };  // The compiler checks exhaustiveness for enum!
}
```

## 12. Text Blocks

For multiline strings: SQL, JSON, YAML.

```java
// BAD: Concatenation
String sql = "SELECT u.id, u.name " +
    "FROM users u " +
    "WHERE u.status = 'ACTIVE' " +
    "ORDER BY u.name";

// GOOD: Text block (Java 15+)
String sql = """
    SELECT u.id, u.name
    FROM users u
    WHERE u.status = 'ACTIVE'
    ORDER BY u.name
    """;

// JSON template
String json = """
    {
        "userId": "%s",
        "action": "%s",
        "timestamp": "%s"
    }
    """.formatted(userId, action, Instant.now());
```
