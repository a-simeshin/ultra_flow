---
type: Reference
title: "Browser tests and test data"
topic: java-testing-e2e
version: 4
tags: [java, java17, java25, testing, e2e, frontend]
---
# Browser tests and test data

Keep browser tests to critical journeys and run the browser in a container
(Context7: Testcontainers webdriver containers, Selenide).

Arm64 machines: `selenium/standalone-chrome` has arm64 images only from
Selenium 4.47.0 (Edge is still amd64 only), and an amd64 image under emulation
dies with "NoSuchSessionException: session deleted". Spring Boot's managed
`selenium.version` can be older, and a tool that passes an explicit image tag
skips Testcontainers' own arm64 fallback. Pin `selenium.version` to 4.47.0 or
later, or use `selenium/standalone-chromium`.

Build request payloads and expected JSON with the Boot-configured
`JsonMapper` injected into the test. On Spring Boot 4 the HTTP layer uses
Jackson 3, whose defaults changed (Context7: Jackson 3 changes to defaults),
so a hand-built Jackson 2 `ObjectMapper` in a test no longer matches what
the application sends.

Checked 2027-01-01 against [grails-core PR #16626: Selenium arm64 images (2026)](https://github.com/apache/grails-core/pull/16626)
and [Spring Boot 4 and Jackson 3: the changes that break your build first (2026)](https://dev.to/tutorialsmania/spring-boot-4-and-jackson-3-the-changes-that-break-your-build-first-1ehl).
