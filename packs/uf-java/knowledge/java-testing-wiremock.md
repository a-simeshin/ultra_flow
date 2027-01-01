---
type: Reference
title: "External API Tests (WireMock)"
topic: java-testing-wiremock
version: 1
tags: [java, java17, java25, testing, http, mocking]
---
## 11. External API Tests (WireMock)

```java
@Epic("External Integrations")
@Feature("Payment Gateway")
@WireMockTest(httpPort = 8089)
class PaymentGatewayIntegrationTest extends BaseIntegrationTest {

    @Test
    @Story("Successful payment")
    void processPayment_whenGatewayReturnsSuccess_updatesOrder() {
        // given
        final Order order = orderRepository.save(createTestOrder());

        stubFor(post(urlEqualTo("/api/payments"))
            .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {
                        "transactionId": "txn-123",
                        "status": "SUCCESS"
                    }
                    """)));

        // when
        final ResponseEntity<Order> response = restTemplate.postForEntity(
            "/api/orders/{id}/pay",
            null,
            Order.class,
            order.getId()
        );

        // then
        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(response.getBody().getStatus()).isEqualTo(OrderStatus.PAID);

        verify(postRequestedFor(urlEqualTo("/api/payments"))
            .withRequestBody(containing(order.getId())));
    }

    @Test
    @Story("Gateway error")
    void processPayment_whenGatewayFails_returns502() {
        // given
        final Order order = orderRepository.save(createTestOrder());

        stubFor(post(urlEqualTo("/api/payments"))
            .willReturn(aResponse()
                .withStatus(500)
                .withBody("Internal Server Error")));

        // when
        final ResponseEntity<ErrorResponse> response = restTemplate.postForEntity(
            "/api/orders/{id}/pay",
            null,
            ErrorResponse.class,
            order.getId()
        );

        // then
        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.BAD_GATEWAY);
    }

    @Test
    @Story("Timeout")
    void processPayment_whenGatewayTimeout_returns504() {
        // given
        final Order order = orderRepository.save(createTestOrder());

        stubFor(post(urlEqualTo("/api/payments"))
            .willReturn(aResponse()
                .withFixedDelay(5000)  // Timeout
                .withStatus(200)));

        // when
        final ResponseEntity<ErrorResponse> response = restTemplate.postForEntity(
            "/api/orders/{id}/pay",
            null,
            ErrorResponse.class,
            order.getId()
        );

        // then
        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.GATEWAY_TIMEOUT);
    }
}
```
