---
type: Reference
title: "Package Structure & Maven Configuration"
topic: java-testing-maven
version: 1
tags: [java, java17, java25, testing, build, ci]
---
# Part 6: Package Structure & Maven Configuration

## 20. Separate unit and Integration Tests

```
src/
├── main/java/
│   └── com/example/order/
│       ├── controller/
│       ├── service/
│       └── repository/
└── test/java/
    └── com/example/order/
        ├── unit/                          # Unit tests (Surefire)
        │   ├── service/
        │   │   └── OrderServiceTest.java  # *Test.java
        │   └── TestDataBuilders.java
        └── integration/                   # Integration tests (Failsafe)
            ├── BaseIntegrationTest.java
            ├── api/
            │   └── OrderControllerIT.java # *IT.java
            ├── kafka/
            │   └── OrderKafkaIT.java
            └── repository/
                └── OrderRepositoryIT.java
```

**Naming conventions:**
- `*Test.java`: Unit tests → **Surefire** (./mvnw test)
- `*IT.java`: Integration tests → **Failsafe** (./mvnw verify)

## 21. Properties

```xml
<properties>
    <jacoco.version>0.8.12</jacoco.version>
    <allure.version>2.29.0</allure.version>
    <aspectj.version>1.9.24</aspectj.version>
    <surefire.version>3.5.3</surefire.version>
    <failsafe.version>3.5.3</failsafe.version>

    <!-- JaCoCo writes its -javaagent here, empty by default -->
    <argLine></argLine>
</properties>
```

## 22. JaCoCo Plugin

```xml
<plugin>
    <groupId>org.jacoco</groupId>
    <artifactId>jacoco-maven-plugin</artifactId>
    <version>${jacoco.version}</version>
    <executions>
        <!-- Writes -javaagent to property argLine -->
        <execution>
            <id>prepare-agent</id>
            <goals>
                <goal>prepare-agent</goal>
            </goals>
        </execution>

        <execution>
            <id>report</id>
            <phase>test</phase>
            <goals>
                <goal>report</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

**Quality gate (in a separate profile or in pluginManagement):**

```xml
<execution>
    <id>check</id>
    <phase>verify</phase>
    <goals>
        <goal>check</goal>
    </goals>
    <configuration>
        <rules>
            <rule>
                <element>BUNDLE</element>
                <limits>
                    <limit>
                        <counter>LINE</counter>
                        <value>COVEREDRATIO</value>
                        <minimum>0.80</minimum>
                    </limit>
                    <limit>
                        <counter>BRANCH</counter>
                        <value>COVEREDRATIO</value>
                        <minimum>0.80</minimum>
                    </limit>
                </limits>
            </rule>
        </rules>
        <excludes>
            <exclude>**/*Config.class</exclude>
            <exclude>**/*Properties.class</exclude>
            <exclude>**/Application.class</exclude>
        </excludes>
    </configuration>
</execution>
```

## 23. Surefire Plugin (Unit Tests)

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>${surefire.version}</version>
    <configuration>
        <!--
            ${argLine} = JaCoCo writes its own -javaagent
            -XX:+EnableDynamicAgentLoading = for Java 21+
            -javaagent:aspectjweaver = for Allure @Step
        -->
        <argLine>${argLine} -XX:+EnableDynamicAgentLoading -Dfile.encoding=${project.build.sourceEncoding} -javaagent:"${settings.localRepository}/org/aspectj/aspectjweaver/${aspectj.version}/aspectjweaver-${aspectj.version}.jar"</argLine>

        <includes>
            <include>**/*Test.java</include>
        </includes>
        <excludes>
            <exclude>**/*IT.java</exclude>
        </excludes>

        <systemPropertyVariables>
            <allure.results.directory>${project.build.directory}/allure-results</allure.results.directory>
        </systemPropertyVariables>
    </configuration>
    <dependencies>
        <dependency>
            <groupId>org.aspectj</groupId>
            <artifactId>aspectjweaver</artifactId>
            <version>${aspectj.version}</version>
        </dependency>
    </dependencies>
</plugin>
```

## 24. Failsafe Plugin (Integration Tests)

**Usually in a separate profile `integration-tests`:**

```xml
<profiles>
    <profile>
        <id>integration-tests</id>
        <build>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-failsafe-plugin</artifactId>
                    <version>${failsafe.version}</version>
                    <executions>
                        <execution>
                            <goals>
                                <goal>integration-test</goal>
                                <goal>verify</goal>
                            </goals>
                        </execution>
                    </executions>
                    <configuration>
                        <argLine>${argLine} -XX:+EnableDynamicAgentLoading -Dfile.encoding=${project.build.sourceEncoding} -javaagent:"${settings.localRepository}/org/aspectj/aspectjweaver/${aspectj.version}/aspectjweaver-${aspectj.version}.jar"</argLine>

                        <includes>
                            <include>**/*IT.java</include>
                        </includes>

                        <systemPropertyVariables>
                            <allure.results.directory>${project.build.directory}/allure-results</allure.results.directory>
                        </systemPropertyVariables>
                    </configuration>
                    <dependencies>
                        <dependency>
                            <groupId>org.aspectj</groupId>
                            <artifactId>aspectjweaver</artifactId>
                            <version>${aspectj.version}</version>
                        </dependency>
                    </dependencies>
                </plugin>
            </plugins>
        </build>
    </profile>
</profiles>
```

## 25. Allure Maven Plugin

```xml
<plugin>
    <groupId>io.qameta.allure</groupId>
    <artifactId>allure-maven</artifactId>
    <version>2.15.2</version>
    <configuration>
        <reportVersion>${allure.version}</reportVersion>
        <resultsDirectory>${project.build.directory}/allure-results</resultsDirectory>
    </configuration>
</plugin>
```

## 26. Run commands

```bash
# Unit tests only (fast, no Docker)
./mvnw test

# Integration tests (profile)
./mvnw verify -Pintegration-tests

# Coverage check (profile)
./mvnw verify -Pcoverage

# Allure report
./mvnw allure:serve
```

## 27. Test Dependencies (pom.xml)

```xml
<dependencies>
    <!-- Spring Boot Test (JUnit 5 + Mockito + AssertJ) -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <!-- Testcontainers -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-testcontainers</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>postgresql</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>kafka</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>

    <!-- Awaitility for async tests -->
    <dependency>
        <groupId>org.awaitility</groupId>
        <artifactId>awaitility</artifactId>
        <scope>test</scope>
    </dependency>

    <!-- WireMock for external APIs -->
    <dependency>
        <groupId>org.wiremock</groupId>
        <artifactId>wiremock-standalone</artifactId>
        <version>3.3.1</version>
        <scope>test</scope>
    </dependency>

    <!-- Allure JUnit 5 -->
    <dependency>
        <groupId>io.qameta.allure</groupId>
        <artifactId>allure-junit5</artifactId>
        <version>${allure.version}</version>
        <scope>test</scope>
    </dependency>

    <!-- AspectJ for Allure @Step -->
    <dependency>
        <groupId>org.aspectj</groupId>
        <artifactId>aspectjweaver</artifactId>
        <version>${aspectj.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

---

# Quick Checklist

**Test structure:**
- [ ] Naming: `method_condition_expectedResult`
- [ ] Given-When-Then with comments
- [ ] AssertJ assertions (not JUnit)
- [ ] Allure: @Epic, @Feature, @Story, @Severity, @Step

**Organization:**
- [ ] @Nested classes to group tests by method
- [ ] TestDataBuilders for reuse
- [ ] Separate packages for `unit/` and `integration/`

**Naming conventions:**
- [ ] `*Test.java`: Unit tests (Surefire, ./mvnw test)
- [ ] `*IT.java`: Integration tests (Failsafe, ./mvnw verify)

**Integration tests (primary suite):**
- [ ] For unusual code, check Context7 for real uses of the API
- [ ] Design realistic test scenarios (go beyond coverage)
- [ ] **Start with positive** scenarios (happy path)
- [ ] **Then critical failure cases** (404, 400, 409, 401/403)
- [ ] **Avoid performance benchmarks** (for JMeter/Gatling)
- [ ] **Podman** configured: `DOCKER_HOST`, `TESTCONTAINERS_RYUK_DISABLED=true`
- [ ] BaseIntegrationTest with Testcontainers
- [ ] HTTP endpoints via TestRestTemplate
- [ ] Kafka through a real broker (Testcontainers)
- [ ] JDBC through a real PostgreSQL (Testcontainers)
- [ ] External APIs via WireMock

**Unit tests (for coverage):**
- [ ] Edge cases with Mockito
- [ ] Validation branches
- [ ] Error handling paths

**E2E tests (if using frontend):**
- [ ] Selenide + BrowserWebDriverContainer
- [ ] ARM64: `seleniarm/standalone-chromium` (Apple M1/M2/M3)
- [ ] x86_64: `selenium/standalone-chrome`
- [ ] Podman: `host.containers.internal` instead of localhost
- [ ] ChromeOptions: `--no-sandbox`, `--disable-gpu`, `--disable-dev-shm-usage`
- [ ] Allure-Selenide: screenshots on failure
- [ ] Page Objects for reuse

**Maven plugins:**
- [ ] Properties: `<argLine></argLine>` (empty until JaCoCo populates it)
- [ ] JaCoCo: prepare-agent (writes to argLine)
- [ ] Surefire/Failsafe argLine: `${argLine} -XX:+EnableDynamicAgentLoading -javaagent:"${settings.localRepository}/org/aspectj/aspectjweaver/${aspectj.version}/aspectjweaver-${aspectj.version}.jar"`
- [ ] Failsafe in profile `integration-tests`
- [ ] Allure: allure-maven for reports

**Coverage:**
- [ ] LINE ≥ 80%
- [ ] BRANCH ≥ 80%
- [ ] JaCoCo check on merged.exec
