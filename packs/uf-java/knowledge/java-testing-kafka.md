---
type: Reference
title: "Kafka integration tests"
topic: java-testing-kafka
version: 2
tags: [java, java17, java25, testing, messaging]
---
# Kafka integration tests

Run a real broker (Testcontainers `apache/kafka`) and keep tests isolated from
each other's events. A topic outlives the test that wrote to it, so a consumer
shared across tests, or an assertion on "the first record polled", can pass on
an event another test produced or fail on offsets left behind.

For an outbound event, create a fresh consumer in the test with a unique
group id (Spring Kafka's `KafkaTestUtils` builds the properties and reads from
the earliest offset by default), then look for the record whose key or id
belongs to the entity this test created. Assert the payload through the same
deserializer the real consumers use, not by comparing JSON strings. Close the
consumer at the end of the test.

For an inbound event, publish it with the application's producer settings and
assert the observable effect (the database row, the outbound call) with
Awaitility and a deadline, never a sleep. Cover the failure path too: a
malformed or poison message must land in the dead letter topic or be logged
and skipped without blocking the partition.

Checked 2027-01-01 against [Spring for Apache Kafka testing](https://docs.spring.io/spring-kafka/reference/testing.html),
[Spring Kafka error handling](https://docs.spring.io/spring-kafka/reference/kafka/annotation-error-handling.html),
the [Testcontainers Kafka module](https://java.testcontainers.org/modules/kafka/)
and [Awaitility usage](https://www.awaitility.org/docs/usage/basics/).
