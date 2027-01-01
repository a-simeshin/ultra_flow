---
type: Reference
title: "Choosing Java build checks"
topic: java-build
version: 4
tags: [java, java17, java21, java25, build, testing, ci]
---
# Choosing Java build checks

When both `mvnw` and `gradlew` exist the pack defaults to Maven; override per
path if CI uses Gradle. CI decides which checks gate a merge: parent POMs,
profiles and convention plugins add checks the local build file does not show,
so read the effective configuration (Context7: Maven help effective-pom,
Gradle task graph) before choosing what to run.

Test JVM arguments must compose, and the failure is silent: a hardcoded
Surefire or Failsafe `<argLine>` (often added for `--add-opens` or for
Mockito's `-javaagent` on JDK 21 and later) drops JaCoCo's agent, the build
stays green and `jacoco:check` skips for lack of execution data, so the
coverage gate never runs. The fix: Context7 JaCoCo prepare-agent
(`@{argLine}`).

Prove every coverage or lint gate once by breaking it and watching the
wrapper build fail; "Skipping JaCoCo execution due to missing execution data
file" in the log means the gate is inert.

Take versions from the BOM the project already imports, but check that a
managed version still fits the platform: Testcontainers 2 renamed every
module to `testcontainers-<module>`, and Spring Boot's managed Selenium may
predate the arm64 browser images (see the browser test page).

Checked 2027-01-01 against [SophiaData PR #273: JaCoCo never collected data](https://github.com/SophiaData/Bigdata_Code_Tutorial/pull/273)
and [kiwi-parent PR #469: Mockito as an explicit agent with @{argLine}](https://github.com/kiwiproject/kiwi-parent/pull/469).
