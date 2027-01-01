---
type: Reference
title: "Browser tests and test data"
topic: java-testing-e2e
version: 2
tags: [java, java17, java25, testing, e2e, frontend]
---
# Browser tests and test data

Keep browser tests few and aimed at critical user journeys; cover the rest
with HTTP and integration tests, which are faster and fail more precisely.

Run the browser in a container so every machine and CI runner uses the same
one: Testcontainers `BrowserWebDriverContainer` with the official Selenium
image. Use `selenium/standalone-chromium` when the team has ARM machines: it
is multi-arch since Selenium 4.21, while the community `seleniarm` images were
archived in 2024 and the Chrome and Edge images stay amd64 only. Start the application
on a random port, expose that port to containers and open it through
`host.testcontainers.internal` instead of a runtime-specific host name.

With Selenide, rely on its checks (`shouldHave`, `shouldBe`), which wait for
the condition, instead of sleeps or explicit waits. Select elements by a
dedicated `data-testid` attribute rather than CSS classes or text that
designers change. Save a screenshot and the page source on failure so a red CI
run can be diagnosed without a rerun.

Create test data through the application's API or repositories with unique
identifiers per test, so tests can run in parallel and never depend on each
other's leftovers. Build request payloads with the application's own JSON
mapper; on Spring Boot 4 that is Jackson 3 (`tools.jackson`), and a hand-built
Jackson 2 `ObjectMapper` can serialize dates and enums differently from the
application.

Checked 2027-01-01 against [Selenium multi-arch images](https://www.selenium.dev/blog/2024/multi-arch-images-via-docker-selenium/),
[docker-seleniarm (archived)](https://github.com/seleniumhq-community/docker-seleniarm),
[Testcontainers networking](https://java.testcontainers.org/features/networking/),
[Testcontainers WebDriver containers](https://java.testcontainers.org/modules/webdriver_containers/),
[Selenide documentation](https://selenide.org/documentation.html)
and the [Spring Boot 4.0 migration guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide).
