---
type: Reference
title: "Kafka Integration Tests"
topic: java-testing-kafka
version: 1
tags: [java, java17, java25, testing, messaging]
---
## 9. Kafka Integration Tests

```java
@Epic("Messaging")
@Feature("Order Events")
class OrderKafkaIntegrationTest extends BaseIntegrationTest {

    /** Topic for order events. */
    private static final String ORDERS_TOPIC = "orders.events";

    /** Consumer to read messages from Kafka. */
    @Autowired
    private KafkaConsumer<String, OrderEvent> kafkaConsumer;

    @BeforeEach
    void subscribeToTopic() {
        kafkaConsumer.subscribe(List.of(ORDERS_TOPIC));
    }

    @Test
    @Story("Publish events")
    @Severity(SeverityLevel.CRITICAL)
    void createOrder_publishesOrderCreatedEvent() {
        // given
        final CreateOrderRequest request = createValidRequest();

        // when
        restTemplate.postForEntity("/api/orders", request, Order.class);

        // then: verify that the event reached Kafka
        await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
            final ConsumerRecords<String, OrderEvent> records =
                kafkaConsumer.poll(Duration.ofMillis(100));

            assertThat(records).isNotEmpty();

            final OrderEvent event = records.iterator().next().value();
            assertThat(event.getType()).isEqualTo("ORDER_CREATED");
            assertThat(event.getOrderId()).isNotBlank();
        });
    }

    @Test
    @Story("Handle incoming events")
    void paymentCompletedEvent_updatesOrderStatus() {
        // given
        final Order order = orderRepository.save(createTestOrder());
        final PaymentCompletedEvent event = new PaymentCompletedEvent(order.getId());

        // when: send an event to Kafka
        kafkaTemplate.send("payments.events", event.getOrderId(), toJson(event));

        // then: verify that the database reflects the order update
        await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
            final Order updated = orderRepository.findById(order.getId()).orElseThrow();
            assertThat(updated.getStatus()).isEqualTo(OrderStatus.PAID);
        });
    }
}
```
