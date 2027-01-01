---
type: Reference
title: "Choosing Java build checks"
topic: java-build
version: 2
tags: [java, java17, java21, java25, build, testing, ci]
---
# Choosing Java build checks

Run the wrapper committed at the build root (`mvnw`, `gradlew`), never a
globally installed Maven or Gradle. The wrapper pins the tool version, so a
local run and CI build the same way. When both wrappers exist the pack
defaults to Maven; override per path if CI uses Gradle.

CI is the source of truth for which checks gate a merge. Parent POMs, active
profiles, version catalogs and convention plugins add checks that the local
build file does not show, so read the effective configuration (effective POM,
Gradle task graph) before deciding what to run. A coverage or lint rule counts
only when its goal is bound to the lifecycle CI runs; prove a new gate once by
breaking it and watching the build fail.

Keep the inner loop fast and the gate complete. Fast unit tests (`*Test`)
run in Surefire during `test`; tests that need containers or a running app
(`*IT`) run in Failsafe during `verify`, which also tears the environment down
after a failure. Bind Failsafe in the default build, not in an opt-in profile:
otherwise `verify` in CI silently skips every integration test.

Test JVM arguments must compose. JaCoCo injects its agent through the
`argLine` property, so any custom argument line has to include it with late
evaluation (`@{argLine}`), or coverage silently reports zero. On JDK 21 and
later, load Mockito's inline mock maker as an explicit `-javaagent` in the same
argument line; flags that only hide the dynamic agent warning stop working
when the JDK disallows dynamic loading.

Take dependency and plugin versions from the platform BOM the project already
imports (Spring Boot, Testcontainers) instead of pinning them by hand, and
check artifact names against the current major: Testcontainers 2 prefixes
every module with `testcontainers-`. Propose a missing plugin as a separate
build change with the team's versions. Look up goals and configuration keys in
Context7 at the versions the project uses.

Checked 2027-01-01 against the [Maven Wrapper](https://maven.apache.org/tools/wrapper/),
[Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html),
[help:effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html),
[Failsafe](https://maven.apache.org/surefire/maven-failsafe-plugin/),
[JaCoCo prepare-agent](https://www.jacoco.org/jacoco/trunk/doc/prepare-agent-mojo.html),
[Mockito instrumentation on Java 21+](https://github.com/mockito/mockito/blob/main/mockito-core/src/main/java/org/mockito/Mockito.java),
[Spring Boot build systems](https://docs.spring.io/spring-boot/reference/using/build-systems.html)
and the [Testcontainers 2.0.0 release](https://github.com/testcontainers/testcontainers-java/releases/tag/2.0.0).
