---
type: Reference
title: "Error handling in Spring Boot"
topic: java-patterns-errors
version: 1
tags: [java, java17, java25, errors, api]
---
## 13. Error handling in Spring Boot

**Sealed classes / Result pattern are unnecessary.** Spring Boot handles exceptions automatically.

### Custom exceptions with `@ResponseStatus`:

```java
/** Entity not found → 404. */
@ResponseStatus(HttpStatus.NOT_FOUND)
public class NotFoundException extends RuntimeException {
    public NotFoundException(final String message) {
        super(message);
    }
}

/** Business rule conflict → 409. */
@ResponseStatus(HttpStatus.CONFLICT)
public class ConflictException extends RuntimeException {
    public ConflictException(final String message) {
        super(message);
    }
}
```

### `@ControllerAdvice` for global handling:

```java
/** Global exception handler. */
@Slf4j
@RestControllerAdvice
public class GlobalExceptionHandler {

    /** Assert.xxx() throws IllegalArgumentException → 400. */
    @ExceptionHandler(IllegalArgumentException.class)
    public ResponseEntity<ErrorResponse> handleIllegalArgument(final IllegalArgumentException e) {
        log.warn("Validation error: {}", e.getMessage());
        return ResponseEntity.badRequest()
            .body(new ErrorResponse("VALIDATION_ERROR", e.getMessage()));
    }

    /** Bean Validation errors → 400. */
    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ErrorResponse> handleValidation(final MethodArgumentNotValidException e) {
        final String message = e.getBindingResult().getFieldErrors().stream()
            .map(FieldError::getDefaultMessage)
            .collect(Collectors.joining(", "));
        return ResponseEntity.badRequest()
            .body(new ErrorResponse("VALIDATION_ERROR", message));
    }
}

/** Error response. */
public record ErrorResponse(String code, String message) {}
```

### The service throws exceptions:

```java
/** Find an order by ID. */
public Order findById(final String id) {
    Assert.hasText(id, "id cannot be blank");  // → 400 via @ControllerAdvice

    return orderRepository.findById(id)
        .orElseThrow(() -> new NotFoundException("Order not found: " + id));  // → 404
}

/** Cancel an order. */
public Order cancel(final String id) {
    final Order order = findById(id);

    if (order.getStatus() == OrderStatus.SHIPPED) {
        throw new ConflictException("Cannot cancel a shipped order");  // → 409
    }

    order.setStatus(OrderStatus.CANCELLED);
    return orderRepository.save(order);
}
```

### Keep the controller free of try/catch:

```java
@PostMapping
public Order create(@Valid @RequestBody final OrderDto dto) {
    return orderService.createOrder(dto);  // @Valid → 400 if invalid
}

@GetMapping("/{id}")
public Order getById(@PathVariable final String id) {
    return orderService.findById(id);  // NotFoundException → 404
}
```
