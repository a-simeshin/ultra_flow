---
type: Reference
title: "JDBC Integration Tests"
topic: java-testing-jdbc
version: 1
tags: [java, java17, java25, testing, db]
---
## 10. JDBC Integration Tests

```java
@Epic("Persistence")
@Feature("OrderRepository")
class OrderRepositoryIntegrationTest extends BaseIntegrationTest {

    @Nested
    @DisplayName("Custom queries")
    class CustomQueries {

        @Test
        @Story("Find by status")
        void findByStatus_returnsMatchingOrders() {
            // given
            orderRepository.saveAll(List.of(
                createOrderWithStatus(OrderStatus.CREATED),
                createOrderWithStatus(OrderStatus.CREATED),
                createOrderWithStatus(OrderStatus.SHIPPED)
            ));

            // when
            final List<Order> created = orderRepository.findByStatus(OrderStatus.CREATED);

            // then
            assertThat(created).hasSize(2);
            assertThat(created).allMatch(o -> o.getStatus() == OrderStatus.CREATED);
        }

        @Test
        @Story("Find by customer")
        void findByCustomerId_returnsCustomerOrders() {
            // given
            orderRepository.saveAll(List.of(
                createOrderForCustomer("customer-1"),
                createOrderForCustomer("customer-1"),
                createOrderForCustomer("customer-2")
            ));

            // when
            final List<Order> orders = orderRepository.findByCustomerId("customer-1");

            // then
            assertThat(orders).hasSize(2);
        }

        @Test
        @Story("Aggregation")
        void calculateTotalByCustomer_returnsCorrectSum() {
            // given
            orderRepository.saveAll(List.of(
                createOrderWithTotal("customer-1", BigDecimal.valueOf(100)),
                createOrderWithTotal("customer-1", BigDecimal.valueOf(200)),
                createOrderWithTotal("customer-2", BigDecimal.valueOf(500))
            ));

            // when
            final BigDecimal total = orderRepository.calculateTotalByCustomer("customer-1");

            // then
            assertThat(total).isEqualByComparingTo(BigDecimal.valueOf(300));
        }
    }

    @Nested
    @DisplayName("Transactions")
    class Transactions {

        @Test
        @Story("Rollback on failure")
        void whenExceptionThrown_rollbacksTransaction() {
            // given
            final int initialCount = (int) orderRepository.count();

            // when & then
            assertThatThrownBy(() -> orderService.createOrderWithFailingStep(createValidRequest()))
                .isInstanceOf(RuntimeException.class);

            // verify rollback
            assertThat(orderRepository.count()).isEqualTo(initialCount);
        }
    }
}
```
