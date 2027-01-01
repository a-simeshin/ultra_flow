---
type: Reference
title: "Unit tests with mocks for coverage"
topic: java-testing-mockito
version: 1
tags: [java, java17, java25, testing, mocking]
---
# Part 3: Unit tests with mocks for coverage

## 12. Mockito for Edge Cases

```java
/**
 * Unit tests to reach the target coverage.
 * Edge cases that are difficult to reproduce in integration tests.
 */
@Epic("Unit Tests")
@Feature("OrderService")
@ExtendWith(MockitoExtension.class)
class OrderServiceUnitTest {

    @Mock
    private OrderRepository orderRepository;

    @Mock
    private PaymentGateway paymentGateway;

    @Mock
    private NotificationService notificationService;

    @InjectMocks
    private OrderService orderService;

    @Nested
    @DisplayName("Edge cases")
    class EdgeCases {

        @Test
        @Story("Concurrent modification")
        void cancel_whenConcurrentUpdate_retriesAndSucceeds() {
            // given
            final Order order = createTestOrder();
            when(orderRepository.findById(order.getId()))
                .thenReturn(Optional.of(order));
            when(orderRepository.save(any()))
                .thenThrow(new OptimisticLockingFailureException("Concurrent update"))
                .thenReturn(order.withStatus(OrderStatus.CANCELLED));

            // when
            final Order result = orderService.cancel(order.getId());

            // then
            assertThat(result.getStatus()).isEqualTo(OrderStatus.CANCELLED);
            verify(orderRepository, times(2)).save(any());
        }

        @Test
        @Story("Notification failure")
        void createOrder_whenNotificationFails_stillSavesOrder() {
            // given
            final CreateOrderRequest request = createValidRequest();
            final Order savedOrder = createTestOrder();

            when(orderRepository.save(any())).thenReturn(savedOrder);
            doThrow(new RuntimeException("Email service down"))
                .when(notificationService).sendOrderCreatedNotification(any());

            // when
            final Order result = orderService.createOrder(request);

            // then: the order was saved despite the notification failure
            assertThat(result).isNotNull();
            verify(orderRepository).save(any());
        }

        @Test
        @Story("Partial payment")
        void processPayment_whenPartiallyPaid_updatesRemainingAmount() {
            // given
            final Order order = createOrderWithTotal(BigDecimal.valueOf(1000));
            when(orderRepository.findById(order.getId())).thenReturn(Optional.of(order));
            when(paymentGateway.charge(any())).thenReturn(
                new PaymentResult(BigDecimal.valueOf(500), PaymentStatus.PARTIAL)
            );

            // when
            orderService.processPayment(order.getId());

            // then
            verify(orderRepository).save(argThat(o ->
                o.getRemainingAmount().equals(BigDecimal.valueOf(500))
            ));
        }
    }

    @Nested
    @DisplayName("Validation branches")
    class ValidationBranches {

        @Test
        void createOrder_withNullRequest_throwsException() {
            assertThatThrownBy(() -> orderService.createOrder(null))
                .isInstanceOf(IllegalArgumentException.class);
        }

        @Test
        void createOrder_withNegativePrice_throwsException() {
            // given
            final CreateOrderRequest request = CreateOrderRequest.builder()
                .customerId("customer-1")
                .items(List.of(new ItemDto("item-1", BigDecimal.valueOf(-100))))
                .build();

            // when & then
            assertThatThrownBy(() -> orderService.createOrder(request))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("price");
        }
    }
}
```
