---
type: Reference
title: "Basic patterns"
topic: java-testing-structure
version: 1
tags: [java, java17, java25, testing]
---
# Part 1: Basic patterns

## 1. Naming Convention

```java
// Format: method_condition_expectedResult
@Test
void createOrder_withValidItems_returnsOrderWithCorrectTotal() { ... }

@Test
void createOrder_withEmptyItems_throwsIllegalArgumentException() { ... }

@Test
void findById_whenOrderNotFound_throwsNotFoundException() { ... }
```

## 2. Given-When-Then Structure

The comments `// given`, `// when`, `// then` are **required**.

```java
@Test
void createOrder_withValidItems_calculatesCorrectTotal() {
    // given
    final CreateOrderRequest request = createValidRequest();

    // when
    final Order result = orderService.createOrder(request);

    // then
    assertThat(result.getTotal()).isEqualByComparingTo(BigDecimal.valueOf(300));
}
```

## 3. AssertJ: Fluent Assertions

```java
// Collections
assertThat(orders)
    .hasSize(2)
    .extracting(Order::getStatus)
    .containsExactly(OrderStatus.CREATED, OrderStatus.SHIPPED);

// Exceptions
assertThatThrownBy(() -> service.findById(null))
    .isInstanceOf(IllegalArgumentException.class)
    .hasMessageContaining("id cannot be blank");

// Objects
assertThat(result)
    .isNotNull()
    .satisfies(order -> {
        assertThat(order.getId()).isNotBlank();
        assertThat(order.getTotal()).isPositive();
    });
```

## 4. Allure Annotations

```java
@Epic("Orders")
@Feature("Create an order")
class OrderServiceIntegrationTest {

    @Test
    @Story("Successful creation")
    @Description("Check order creation with valid data and the calculated total")
    @Severity(SeverityLevel.CRITICAL)
    void createOrder_withValidItems_success() {
        // ...
    }

    @Test
    @Story("Validation")
    @Description("Check that orders without items are rejected")
    @Severity(SeverityLevel.NORMAL)
    void createOrder_withEmptyItems_throwsException() {
        // ...
    }
}
```

### Allure @Step for readable reports

```java
@Test
@Story("Full order lifecycle")
void orderLifecycle_fromCreationToDelivery() {
    // given
    final String orderId = createOrder();

    // when
    payForOrder(orderId);
    shipOrder(orderId);
    deliverOrder(orderId);

    // then
    assertOrderStatus(orderId, OrderStatus.DELIVERED);
}

@Step("Create an order")
private String createOrder() {
    final CreateOrderRequest request = createValidRequest();
    final Order order = orderService.createOrder(request);
    return order.getId();
}

@Step("Pay for the order {orderId}")
private void payForOrder(final String orderId) {
    paymentService.processPayment(orderId);
}

@Step("Ship the order {orderId}")
private void shipOrder(final String orderId) {
    shippingService.ship(orderId);
}

@Step("Deliver the order {orderId}")
private void deliverOrder(final String orderId) {
    deliveryService.deliver(orderId);
}

@Step("Check order status {orderId} = {expectedStatus}")
private void assertOrderStatus(final String orderId, final OrderStatus expectedStatus) {
    final Order order = orderService.findById(orderId);
    assertThat(order.getStatus()).isEqualTo(expectedStatus);
}
```

## 5. Nested Test Classes

Group tests by scenario for readability in Allure.

```java
@Epic("Orders")
@Feature("OrderService")
class OrderServiceIntegrationTest extends BaseIntegrationTest {

    @Nested
    @DisplayName("createOrder()")
    class CreateOrder {

        @Test
        @Story("Successful creation")
        void withValidItems_returnsOrderWithCorrectTotal() {
            // given
            final CreateOrderRequest request = createValidRequest();

            // when
            final Order result = orderService.createOrder(request);

            // then
            assertThat(result.getId()).isNotBlank();
            assertThat(result.getTotal()).isEqualByComparingTo(BigDecimal.valueOf(300));
        }

        @Test
        @Story("Validation")
        void withEmptyItems_throwsIllegalArgumentException() {
            // given
            final CreateOrderRequest request = CreateOrderRequest.builder()
                .customerId("customer-1")
                .items(List.of())
                .build();

            // when & then
            assertThatThrownBy(() -> orderService.createOrder(request))
                .isInstanceOf(IllegalArgumentException.class);
        }

        @Test
        @Story("Validation")
        void withNullCustomerId_throwsIllegalArgumentException() {
            // given
            final CreateOrderRequest request = CreateOrderRequest.builder()
                .customerId(null)
                .items(List.of(createValidItem()))
                .build();

            // when & then
            assertThatThrownBy(() -> orderService.createOrder(request))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("customerId");
        }
    }

    @Nested
    @DisplayName("findById()")
    class FindById {

        @Test
        @Story("Successful lookup")
        void whenExists_returnsOrder() {
            // given
            final Order created = orderService.createOrder(createValidRequest());

            // when
            final Order found = orderService.findById(created.getId());

            // then
            assertThat(found.getId()).isEqualTo(created.getId());
        }

        @Test
        @Story("Error handling")
        void whenNotFound_throwsNotFoundException() {
            // when & then
            assertThatThrownBy(() -> orderService.findById("non-existent"))
                .isInstanceOf(NotFoundException.class);
        }
    }

    @Nested
    @DisplayName("cancel()")
    class Cancel {

        @Test
        @Story("Successful cancellation")
        void whenCreated_cancelsSuccessfully() {
            // given
            final Order order = orderService.createOrder(createValidRequest());

            // when
            final Order cancelled = orderService.cancel(order.getId());

            // then
            assertThat(cancelled.getStatus()).isEqualTo(OrderStatus.CANCELLED);
        }

        @Test
        @Story("Business rules")
        void whenShipped_throwsConflictException() {
            // given
            final Order order = createShippedOrder();

            // when & then
            assertThatThrownBy(() -> orderService.cancel(order.getId()))
                .isInstanceOf(ConflictException.class)
                .hasMessageContaining("shipped");
        }
    }
}
```
