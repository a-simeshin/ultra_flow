---
type: Reference
title: "Real integration tests"
topic: java-testing-integration
version: 1
tags: [java, java17, java25, testing, integration]
---
# Part 2: Real integration tests

## 6. Podman + Testcontainers

**Use Podman instead of Docker.** Setup by operating system:

### Linux

```bash
# ~/.bashrc or ~/.zshrc
export DOCKER_HOST=unix://${XDG_RUNTIME_DIR}/podman/podman.sock
```

### MacOS

```bash
# ~/.bashrc or ~/.zshrc
export DOCKER_HOST=unix://$(podman machine inspect --format '{{.ConnectionInfo.PodmanSocket.Path}}')
export TESTCONTAINERS_DOCKER_SOCKET_OVERRIDE=/var/run/docker.sock
```

### Rootless mode (disable Ryuk)

```bash
# Ryuk does not work in rootless mode
export TESTCONTAINERS_RYUK_DISABLED=true
```

### Verification

```bash
# Podman running?
podman info

# Testcontainers detect Podman?
./mvnw test -Dtest=SomeIT -X | grep -i "docker\|podman"
```

## 7. Base Integration Test Class (Testcontainers)

```java
/**
 * Base class for integration tests.
 * Start real PostgreSQL and Kafka instances with Testcontainers.
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Testcontainers
@ActiveProfiles("test")
public abstract class BaseIntegrationTest {

    /** PostgreSQL container shared across all tests. */
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres = new PostgreSQLContainer<>("postgres:16-alpine");

    /** Kafka container shared across all tests. */
    @Container
    @ServiceConnection
    static KafkaContainer kafka = new KafkaContainer(
        DockerImageName.parse("confluentinc/cp-kafka:7.5.0")
    );

    /** HTTP client for testing REST API. */
    @Autowired
    protected TestRestTemplate restTemplate;

    /** Kafka consumer to verify sent messages. */
    @Autowired
    protected KafkaTemplate<String, String> kafkaTemplate;

    /** Repository for preparing test data. */
    @Autowired
    protected OrderRepository orderRepository;

    @BeforeEach
    void cleanUp() {
        orderRepository.deleteAll();
    }
}
```

### application-test.yml

```yaml
spring:
  # Testcontainers configures this automatically via @ServiceConnection
  datasource:
    # Will be overridden Testcontainers
  kafka:
    # Will be overridden Testcontainers

  jpa:
    hibernate:
      ddl-auto: create-drop
    show-sql: true

logging:
  level:
    org.springframework.test: DEBUG
    org.testcontainers: INFO
```
