---
type: Reference
title: "HTTP Integration Tests"
topic: java-testing-http
version: 1
tags: [java, java17, java25, testing, http, api]
---
## 8. HTTP Integration Tests

```java
@Epic("REST API")
@Feature("Orders API")
class OrderControllerIntegrationTest extends BaseIntegrationTest {

    @Nested
    @DisplayName("POST /api/orders")
    class CreateOrderEndpoint {

        @Test
        @Story("Successful creation")
        @Severity(SeverityLevel.CRITICAL)
        void withValidRequest_returns201AndOrder() {
            // given
            final CreateOrderRequest request = CreateOrderRequest.builder()
                .customerId("customer-1")
                .items(List.of(
                    new ItemDto("product-1", BigDecimal.valueOf(100)),
                    new ItemDto("product-2", BigDecimal.valueOf(200))
                ))
                .build();

            // when
            final ResponseEntity<Order> response = restTemplate.postForEntity(
                "/api/orders",
                request,
                Order.class
            );

            // then
            assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
            assertThat(response.getBody()).isNotNull();
            assertThat(response.getBody().getId()).isNotBlank();
            assertThat(response.getBody().getTotal()).isEqualByComparingTo(BigDecimal.valueOf(300));

            // verify persisted in DB
            final Optional<Order> fromDb = orderRepository.findById(response.getBody().getId());
            assertThat(fromDb).isPresent();
        }

        @Test
        @Story("Validation")
        void withEmptyItems_returns400() {
            // given
            final CreateOrderRequest request = CreateOrderRequest.builder()
                .customerId("customer-1")
                .items(List.of())
                .build();

            // when
            final ResponseEntity<ErrorResponse> response = restTemplate.postForEntity(
                "/api/orders",
                request,
                ErrorResponse.class
            );

            // then
            assertThat(response.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
            assertThat(response.getBody().code()).isEqualTo("VALIDATION_ERROR");
        }
    }

    @Nested
    @DisplayName("GET /api/orders/{id}")
    class GetOrderEndpoint {

        @Test
        @Story("Successful request")
        void whenExists_returns200AndOrder() {
            // given
            final Order saved = orderRepository.save(createTestOrder());

            // when
            final ResponseEntity<Order> response = restTemplate.getForEntity(
                "/api/orders/{id}",
                Order.class,
                saved.getId()
            );

            // then
            assertThat(response.getStatusCode()).isEqualTo(HttpStatus.OK);
            assertThat(response.getBody().getId()).isEqualTo(saved.getId());
        }

        @Test
        @Story("Error handling")
        void whenNotFound_returns404() {
            // when
            final ResponseEntity<ErrorResponse> response = restTemplate.getForEntity(
                "/api/orders/{id}",
                ErrorResponse.class,
                "non-existent-id"
            );

            // then
            assertThat(response.getStatusCode()).isEqualTo(HttpStatus.NOT_FOUND);
        }
    }
}
```
