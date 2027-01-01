---
type: Reference
title: "Choosing Java build checks"
topic: java-build
version: 1
tags: [java, java17, java21, java25, build, testing, ci]
---
# Choosing Java build checks

Use the wrapper committed at the build root. Restore a missing wrapper before
running checks. On Windows use `mvnw.cmd` or `gradlew.bat`. When both wrappers
exist, the pack defaults to Maven. Override the commands per path if CI uses
Gradle instead.

Run `python <pack>/modules/validate.py --detect` from that root to list
candidate commands for directly declared plugins. Compare them with CI before
approval. Parent POMs, active profiles, version catalogs and convention plugins
may supply additional checks. Propose missing plugins in a separate build
change with the team's versions. Look up configuration and library APIs in
Context7 at the versions the project uses.

| Check | Maven | Gradle |
| --- | --- | --- |
| Fast tests | `./mvnw -q test` | `./gradlew test` |
| Full build checks | `./mvnw -q verify` | `./gradlew check` |
| JUnit XML | `target/surefire-reports/TEST-*.xml` | `build/test-results/test/TEST-*.xml` |
| Formatting | Spotless on edit | Spotless on edit |
| Static analysis | `./mvnw -q checkstyle:check pmd:check` | `./gradlew checkstyleMain checkstyleTest pmdMain pmdTest` |

Keep only configured goals in the proposed lint command. Include SpotBugs
where enabled. Error Prone runs during compilation and ArchUnit rules run
with tests. Check that Maven binds JaCoCo's check goal to verify and that
Gradle declares coverage limits before relying on coverage enforcement.
Run OSS Index with the team's credentials.

Java has no B11 directive exceptions. Review Checkstyle's
`MissingJavadocMethod` and `JavadocType` settings, including the separate
`MissingJavadocType` check for absent comments. Check whether `-Xdoclint`
enables missing documentation warnings that `-Werror` promotes to errors.
Resolve conflicts with the team before enabling B11.
