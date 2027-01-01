# Pack knowledge review

Pack knowledge is injected into a coding agent's context while it works on a stack, and Context7 already serves the
tool and library documentation at the project's versions. A page earns its place only when it states a current
engineering practice for the stack (how to structure, test, verify and ship the work), with the reason, a recommended
default and the trade-off (backlog: "Knowledge value review").

## Rubric

Each page is challenged on four lenses: **doc paraphrase** (the tool docs already say it), **outdated** (lags current
practice, checked against recent sources with the date), **generic** (fits any stack) and **expert disagreement** (a
senior engineer on the stack would reject it). The reviewer prompt is [`dev/knowledge-review.md`](../dev/knowledge-review.md).

## Method

- **Round 1.** Three independent reviewers per group of packs, each in a fresh context without the others' answers. A
  page survived when at most one of the three refuted it. Refuted pages were rewritten to current practice, merged or
  deleted; surviving pages with a factual error named by one reviewer were fixed.
- **Spot check 1 failed.** A fresh reviewer refuted 10 of 10 random pages as paraphrase: the rewrites leaned on the tools'
  own guides and best-practice pages, which Context7 serves as well. Lens 1 and the source rule in
  [`dev/knowledge-review.md`](../dev/knowledge-review.md) were tightened: advice an official page gives is paraphrase even
  when correct, and that page is not a source for it.
- **Round 2.** Every page was condensed to what no official page says: choices between tools with the trade-off, traps
  where tools meet, defaults that differ from the tool's own, and how the stack meets uf's gates. A practice that could
  not be backed by a source opened in the session (release note, issue, maintainer post, real projects) was cut.
- **Spot check 2** on 10 new random pages refuted 3 as paraphrase (their main paragraph was on one official page).
- **Strict pass.** Every remaining page was compared paragraph by paragraph with the official pages on its topic;
  documented advice became a one-line `Context7:` pointer. 36 pages were trimmed, 1 more deleted, 1 more merged, and two
  factual errors found on the way were fixed (PHPUnit 12 leftover annotations, pandas 3 chained assignment).
- **Spot check 3** by a fresh reviewer on 10 random pages not sampled before: 10 of 10 survive, none is a paraphrase.
- Every pack keeps its tags; `okf_reindex.py packs/<pack> --no-push` reports `problems: 0` and `uf stack check` passes for
  all 39 packs.

To repeat after a wave, give `dev/knowledge-review.md` to three reviewers per group, then build the tables with
`python3 dev/knowledge_review.py --reviews <reviewer JSON...> --rewrites <rewrite JSON...>` (later files win, so pass
the rounds in order).

## Review of 2027-01-01 (waves 1 to 3)

112 pages in 39 packs became 58 pages (about 8,800 words instead of 31,300): 58 kept (22 condensed in round 2, 36
trimmed again in the strict pass), 33 merged into another page of the same pack, 21 deleted. "Refuted by" and "Reason"
are from round 1; "Outcome" and "Sources" are the final state. uf-vue and uf-swiftui keep no page of their own; their
base packs' pages (uf-typescript, uf-swift) apply. Some practices were cut only because no current source could be
opened during the review (for example most of uf-flask); they can come back with a source.

### uf-airflow

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `airflow-retries.md` | 0/3 | survives | trimmed | Cheap deterministic top-level code, a DagBag check that asserts DAG IDs and edges (not just zero import errors), interval-bound atomic partition replacement and retry-after-publication tests match current Airflow 3 practice; the citation should point at the stable docs (3.4.1) instead of 3.1.0. | [Astronomer: Test Airflow Dags (tests over dag_bag.dags)](https://www.astronomer.io/docs/learn/testing-airflow) (2027-01-01)<br>[Astronomer: Dag writing best practices](https://www.astronomer.io/docs/learn/dag-best-practices) (2027-01-01)<br>[Astronomer: Dag versioning and Dag bundles](https://www.astronomer.io/docs/learn/airflow-dag-versioning) (2027-01-01) |

### uf-android

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `android-kit.md` | 3/3 | refuted (paraphrase) | deleted | State hoisting, ViewModel coordination and repositories around Room/DataStore/network restate the official Android architecture guide; the first paragraph is pack detection, not practice. |  |
| `android-testing.md` | 3/3 | refuted (paraphrase) | trimmed | Semantics-driven Compose tests and waiting on observable state restate the official Compose testing guides; the SDK 36 fixture sentence is internal pack detail. It misses the non-obvious advice (StateRestorationTester instead of rotation, prefer test clock over waitUntil). | [unipad-android #185: run release lint alongside debug lint (Oct 2026)](https://github.com/kimjisub/unipad-android/pull/185) (2027-01-01)<br>[okou #58424: lintRelease would drop src/debug and test source coverage (Dec 2026)](https://github.com/okou-ai/okou/issues/58424) (2027-01-01)<br>[ichor #733: lintDebug with committed baseline, only new findings fail (Oct 2026)](https://github.com/cyrinux/ichor/pull/733) (2027-01-01) |

### uf-angular

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `angular-cart.md` | 0/3 | survives | trimmed | Route-scoped providers over root services, a TestBed scenario through the rendered input that catches zoneless notification gaps, strict templates plus angular-eslint, CLI-builder Vitest and bundle budgets are current Angular 21/22 practice with trade-offs. | [ng test options (reporters, output-file, runner-config, include)](https://angular.dev/cli/test) (2027-01-01)<br>[Angular testing guide (runnerConfig, CLI overrides include and projects)](https://angular.dev/guide/testing) (2027-01-01) |

### uf-aspnetcore

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `aspnetcore-kit.md` | 3/3 | refuted (generic) | deleted | Consistent authz and exception handling, startup config validation, secrets out of logs and cancellation propagation are generic web-service advice with no ASP.NET Core defaults or trade-offs. |  |
| `aspnetcore-testing.md` | 1/3 | survives | trimmed | WebApplicationFactory with overrides applied before startup, the second-service-provider pitfall, anonymous/forbidden/authorized coverage, and real database engine instead of the EF in-memory provider match current practice. | [efcore #35619: query translated on Npgsql throws with InMemory provider (open, updated Dec 2026)](https://github.com/dotnet/efcore/issues/35619) (2027-01-01)<br>[aspnetcore #56731: ASP0000 misses BuildServiceProvider in IServiceCollection extension methods (open)](https://github.com/dotnet/aspnetcore/issues/56731) (2027-01-01) |

### uf-c

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `c-conventions.md` | 2/3 | refuted (generic) | condensed | Single-owner allocation, length-with-pointer and checking cleanup paths are textbook C hygiene stated without a default, reason or trade-off; the B11 sentence is pack-internal, not a practice. | [GCC 14 release notes (stdckdint.h)](https://gcc.gnu.org/gcc-14/changes.html) (2027-01-01)<br>[LWN: Scope-based resource management for the kernel](https://lwn.net/Articles/934679/) (2027-01-01)<br>[Ultra Flow backlog: B11 code without comments (repo, local copy)](https://github.com/a-simeshin/ultra_flow/blob/main/docs/backlog.md) (2027-01-01) |
| `c-testing.md` | 3/3 | refuted (generic) | merged into packs/uf-c/knowledge/c-toolchain.md | Boundary inputs and no fixed sleeps fit any language; the only C content is 'register with CTest', which is CMake documentation. |  |
| `c-toolchain.md` | 3/3 | refuted (paraphrase) | trimmed | Mostly CMake/CTest/Meson command flags (-DCMAKE_EXPORT_COMPILE_COMMANDS, --output-junit, meson test -C) that Context7 serves; it also hand-writes cmake -S/-B lines where current practice commits CMakePresets.json with ci and sanitizer presets. | [GCC instrumentation options (-fsanitize=thread cannot combine with address)](https://gcc.gnu.org/onlinedocs/gcc/Instrumentation-Options.html) (2027-01-01)<br>[CMake GNU.cmake: -DNDEBUG in Release flags](https://github.com/Kitware/CMake/blob/master/Modules/Compiler/GNU.cmake) (2027-01-01)<br>[CMake 3.17 release notes (--no-tests)](https://cmake.org/cmake/help/latest/release/3.17.html) (2027-01-01) |

### uf-cpp

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `cpp-conventions.md` | 1/3 | survives | merged into packs/uf-cpp/knowledge/cpp-toolchain.md (B11 note only; rest generic) | RAII and value ownership, views (string_view/span) only while the owner outlives them, iterator invalidation after mutation and exceptions caught where they can be handled are current C++ Core Guidelines practice with clear C++ specificity. |  |
| `cpp-testing.md` | 3/3 | refuted (generic) | merged into packs/uf-cpp/knowledge/cpp-toolchain.md | Identical to the C page with sleep_for substituted; nothing C++-specific (no framework default such as GoogleTest or Catch2, no sanitizer/TSan run for threaded tests). |  |
| `cpp-toolchain.md` | 3/3 | refuted (paraphrase) | trimmed | Same flag paraphrase as the C toolchain page; misses CMake presets, which the community now uses to keep CI and local builds identical. | [GCC instrumentation options (-fsanitize=thread cannot combine with address)](https://gcc.gnu.org/onlinedocs/gcc/Instrumentation-Options.html) (2027-01-01)<br>[CMake 3.18 release notes (DISCOVERY_MODE PRE_TEST)](https://cmake.org/cmake/help/latest/release/3.18.html) (2027-01-01)<br>[Ultra Flow backlog: B11 code without comments (repo, local copy)](https://github.com/a-simeshin/ultra_flow/blob/main/docs/backlog.md) (2027-01-01) |

### uf-csharp

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `csharp-conventions.md` | 3/3 | refuted (generic) | merged into packs/uf-csharp/knowledge/csharp-testing.md | Keep nullable warnings, validate input, propagate cancellation, dispose in owning scope, follow .editorconfig: generic or doc-level; the last paragraph is pack detection. |  |
| `csharp-testing.md` | 2/3 | refuted (paraphrase) | trimmed | The JUnit reporting flags restate the MTP and logger docs (--report-junit is an experimental Microsoft extension since MTP 2.3); the first paragraph is generic. | [Sheridan.Skills #44: dotnet test --logger refused under Microsoft.Testing.Platform, exit 5 (Dec 2026)](https://github.com/two4suited/Sheridan.Skills/issues/44) (2027-01-01)<br>[Fix: dotnet test falls back to VSTest in Linux CI (Oct 2026)](https://startdebugging.net/2026/10/fix-dotnet-test-falls-back-to-vstest-in-linux-ci-microsoft-testing-platform/) (2027-01-01)<br>[dotnet test: choose a test runner (DOTNET_TEST_RUNNER from .NET 11, updated 2026-11-11)](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-test) (2027-01-01) |

### uf-dart

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `dart-kit.md` | 0/3 | survives | condensed | Upgraded plus downgraded resolution jobs for libraries, consumer-style imports, lockfile reproduction for apps and the publish dry run match dart.dev guidance and common CI practice. Qualification worth adding: many maintainers run only analysis after `dart pub downgrade` because old dev tooling (package:test, frontend_server_client) breaks tests at the floor, or raise dev-dependency floors. | [google/skills_lint.dart #92: only analysis after pub downgrade (2026-10-05)](https://github.com/google/skills_lint.dart/pull/92) (2027-01-01) |

### uf-django

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `django-dependencies.md` | 2/3 | refuted (generic) | condensed | Passing the actor, clock and clients explicitly and keeping request objects out of the domain fits any stack. Keeping ready() free of queries is a long-standing warning in the Django docs, and Django 5.0.8+ emits a RuntimeWarning for it, and override_settings isolation is also in the docs. | [HackSoft Django Styleguide](https://github.com/HackSoftware/Django-Styleguide) (2027-01-01) |
| `django-persistence.md` | 0/3 | survives | condensed | Query-count checks on list views, select_related vs prefetch_related, on_commit dispatch, historical models in data migrations and add-nullable/backfill/enforce are current Django practice; could mention db_default (Django 5.0+) as the cheaper path for constant defaults. | [Add a Non-Null Django Field Safely with db_default](https://www.zero-downtime-schema.com/orm-framework-migration-workflows/django-migrations/adding-a-non-null-field-in-django-without-locking/) (2027-01-01)<br>[Django 5.0 release notes (Field.db_default)](https://docs.djangoproject.com/en/6.0/releases/5.0/) (2027-01-01) |
| `django-routing.md` | 3/3 | refuted (paraphrase) | condensed | App namespaces, named routes, reversing in templates and first-match ordering are the Django URL dispatcher documentation; tenant-scoped lookups is a generic authorization rule with no Django-specific mechanism named. | [OWASP IDOR Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html) (2027-01-01)<br>[django-scopes README](https://github.com/raphaelm/django-scopes) (2027-01-01) |
| `django-testing.md` | 2/3 | refuted (disagreement) | trimmed | The page recommends transaction-aware tests (transaction=True or TransactionTestCase) to observe commit effects. Current practice is django_capture_on_commit_callbacks or TestCase.captureOnCommitCallbacks(execute=True), because transactional tests are slow and flaky. The rest (db marker, force_login, enforce_csrf_checks, django-stubs settings) restates the pytest-django and Django docs. | [TestCase vs TransactionTestCase (updated 2026-10-18)](https://flakytest.dev/guides/testcase-vs-transactiontestcase/) (2027-01-01)<br>[django-stubs README (django_settings_module, strict_settings)](https://github.com/typeddjango/django-stubs) (2027-01-01) |

### uf-express

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `express-routing.md` | 0/3 | survives | trimmed | API 404 before the SPA fallback, four-request regression set checking media type, and the Express 5 root-versus-`/*splat` trap (use `/{*splat}` or a trailing `app.use`) are accurate and a common real-world upgrade failure. | [express5-ready (splat-root warning)](https://github.com/Salman-Labs/express5-ready) (2027-01-01) |

### uf-fastapi

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `fastapi-dependencies.md` | 2/3 | refuted (outdated) | trimmed | Paragraph 1 is a stack-neutral layering rule (resolve identity, pass it to the service) and paragraph 2 restates the lifespan docs. It also ignores the change in FastAPI 0.118 and 0.121: dependencies with yield now exit after the response is sent by default, and scope="function" opts in to early exit. That choice is exactly what decides when a request session closes and whether background tasks can still use it. | [FastAPI 0.118.0 release notes](https://github.com/fastapi/fastapi/releases/tag/0.118.0) (2027-01-01)<br>[FastAPI 0.121.0 release notes](https://github.com/fastapi/fastapi/releases/tag/0.121.0) (2027-01-01)<br>[FastAPI release notes (0.106.0 breaking change)](https://raw.githubusercontent.com/fastapi/fastapi/master/docs/en/docs/release-notes.md) (2027-01-01) |
| `fastapi-persistence.md` | 1/3 | survives | condensed | Reviewing autogenerated Alembic revisions for rename-as-drop/add, running upgrades once as a deploy step rather than in worker startup, and testing upgrades on populated data are current community practice with concrete failure modes. | [Running Alembic Migrations Once, Before the Workers Fork (2026-03-20)](https://philipptheserver.com/posts/alembic-at-entrypoint/) (2027-01-01)<br>[mealie PR #8582: coordinate database init across uvicorn workers (2026-09-27)](https://github.com/mealie-recipes/mealie/pull/8582) (2027-01-01) |
| `fastapi-routing.md` | 3/3 | refuted (paraphrase) | condensed | Declaring /users/me before /users/{user_id} and using a response model to filter output (private columns) are both stated almost verbatim in the FastAPI tutorial (Path Parameters, Response Model), which Context7 serves; grouping by APIRouter is the Bigger Applications tutorial. | [oasdiff: OpenAPI breaking change detection](https://github.com/oasdiff/oasdiff) (2027-01-01) |
| `fastapi-testing.md` | 0/3 | survives | merged into packs/uf-python/knowledge/python-testing-integration.md | Beyond the documented TestClient-in-with and dependency_overrides, it adds practice the docs do not: test the assembled app not ad-hoc routes, assert rejected requests leave the DB unchanged, keep async client and DB on one event loop (AsyncClient does not run lifespan without LifespanManager). |  |

### uf-flask

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `flask-dependencies.md` | 2/3 | refuted (paraphrase) | deleted | Paragraph 1 is the Flask Application Factories and extension init_app pattern, which both the Flask docs and every 2026 guide describe. Passing values into services is generic layering advice. |  |
| `flask-persistence.md` | 3/3 | refuted (generic) | condensed | Commit once, roll back failed writes before reuse, verify the target database before upgrading: this is generic SQLAlchemy/migration hygiene with nothing Flask-specific beyond the Flask-SQLAlchemy docs statement that the session is scoped to the app context; no recommended default or trade-off is named. | [Flask-SQLAlchemy on PyPI (3.1.1, 2023-09-11)](https://pypi.org/pypi/Flask-SQLAlchemy/json) (2027-01-01)<br>[Flask-Migrate on PyPI (4.1.0, 2025-01-10)](https://pypi.org/pypi/Flask-Migrate/json) (2027-01-01)<br>[Running Alembic Migrations Once, Before the Workers Fork (2026-03-20)](https://philipptheserver.com/posts/alembic-at-entrypoint/) (2027-01-01) |
| `flask-routing.md` | 3/3 | refuted (paraphrase) | deleted | Blueprints, registering them in the factory and building links with url_for from endpoint names are the Flask Blueprints and App Factory documentation; the remaining advice (check trailing slashes and methods, consistent error format) is generic. |  |
| `flask-testing.md` | 0/3 | survives | deleted | Goes past the Flask testing docs (fixtures, follow_redirects): inspect the first redirect before following, verify a second client stays anonymous, drive real blueprint registration; relevant given the session-after-redirect bug fixed in 3.1.2. |  |

### uf-flutter

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `flutter-kit.md` | 2/3 | refuted (paraphrase) | condensed | Paragraph 1 restates Flutter's official architecture recommendations (repository owns data, view model exposes UI state, optional domain layer when logic is shared) almost point by point; Context7 serves that page. No state management default (provider, Riverpod, Bloc) or trade-off beyond the docs is given. | [Patrol 4.0 (native dialogs, notifications, WebViews)](https://patrol.leancode.co/) (2027-01-01) |

### uf-go

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `go-conventions.md` | 1/3 | survives | merged into packs/uf-go/knowledge/go-toolchain.md (B11 part only) | Consumer-defined small interfaces, errors with operation context, go.sum committed with its go.mod change, per-module checks and regenerate-not-edit are current Go practice. The revive/B11 note is pack-specific but harmless. |  |
| `go-testing.md` | 3/3 | refuted (outdated) | merged into packs/uf-go/knowledge/go-toolchain.md (synctest choice only) | For a go126-tagged pack it ignores testing/synctest, GA since Go 1.25 (2025-08-12), which is now the standard way to test goroutine and timer code deterministically instead of hand-rolled deadlines. |  |
| `go-toolchain.md` | 3/3 | refuted (outdated) | trimmed | Recommends running gofmt, staticcheck and golangci-lint as separate steps, but golangci-lint v2 bundles staticcheck (merged with gosimple/stylecheck) and runs gofmt as a formatter, so the separate steps duplicate work; tool pinning ignores the Go 1.24 go.mod tool directive. | [golangci-lint v2 migration guide](https://golangci-lint.run/docs/product/migration-guide/) (2027-01-01)<br>[Go blog: go fix (2026-02-17)](https://go.dev/blog/gofix) (2027-01-01)<br>[Ultra Flow backlog: B11 code without comments (repo, local copy)](https://github.com/a-simeshin/ultra_flow/blob/main/docs/backlog.md) (2027-01-01) |

### uf-java

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `java-build.md` | 3/3 | refuted (paraphrase) | trimmed | Most of the page is a table of Maven/Gradle goals, report paths and Checkstyle/doclint keys, which the tool docs serve through Context7; it gives no reason, default or trade-off for choosing checks. | [SophiaData PR #273: JaCoCo never collected data](https://github.com/SophiaData/Bigdata_Code_Tutorial/pull/273) (2027-01-01)<br>[kiwi-parent PR #469: Mockito as explicit agent with @{argLine}](https://github.com/kiwiproject/kiwi-parent/pull/469) (2027-01-01)<br>[grails-core PR #16626: Selenium arm64 images](https://github.com/apache/grails-core/pull/16626) (2027-01-01) |
| `java-patterns-basics.md` | 3/3 | refuted (disagreement) | trimmed | Several house rules contradict current Java practice: a blanket ban on var (OpenJDK's LVTI style guide endorses var where the initializer is clear), @Data on classes that are often entities (known equals/hashCode/lazy-loading traps), Javadoc on every private field, max one nesting level, and a Serena-specific search section; the rest (single responsibility, no global state) is generic. | [@Data on a JPA entity gave us 18,000 duplicate rows](https://dev.to/kamenivanov/data-on-a-jpa-entity-gave-us-a-false-equals-and-18000-duplicate-rows-18nm) (2027-01-01) |
| `java-patterns-errors.md` | 3/3 | refuted (outdated) | trimmed | Recommends @ResponseStatus exceptions and a custom ErrorResponse record; since Spring 6 the standard is RFC 9457 ProblemDetail via ErrorResponseException or a @RestControllerAdvice extending ResponseEntityExceptionHandler. Mapping every IllegalArgumentException to 400 with its message also leaks internal messages. | [spring-framework#37398](https://github.com/spring-projects/spring-framework/issues/37398) (2027-01-01)<br>[Spring Framework 7.1 release notes](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-7.1-Release-Notes) (2027-01-01)<br>[Spring Boot 4.2 and Spring Framework 7.1 for developers](https://www.marmo.dev/spring-boot-4-2/) (2027-01-01) |
| `java-patterns-java17-2.md` | 3/3 | refuted (generic) | merged into java-patterns-java17.md | Named constants and try-with-resources are textbook Java since 7 and add nothing an agent lacks; the example also defines string status constants where an enum is the idiomatic choice. | [JEP 441: Pattern Matching for switch](https://openjdk.org/jeps/441) (2027-01-01)<br>[The try-with-resources Statement](https://docs.oracle.com/javase/tutorial/essential/exceptions/tryResourceClose.html) (2027-01-01) |
| `java-patterns-java17.md` | 3/3 | refuted (paraphrase) | deleted | Records, instanceof patterns, switch expressions and text blocks are explained exactly as in the JEPs and language docs; no project-level default or trade-off (for example records vs JPA entities) is given. |  |
| `java-patterns-java21.md` | 3/3 | refuted (paraphrase) | trimmed | Restates JEP examples for pattern switch, virtual threads and sequenced collections; the virtual-thread snippet (CompletableFuture.supplyAsync on an executor that is never closed) gives no guidance on when to enable them, pinning, or connection-pool limits, which is what practitioners actually weigh. | [InfoQ: Virtual Threads after JDK 24](https://www.infoq.com/articles/virtual-threads-after-jdk24/) (2027-01-01)<br>[Spring Boot 4.2 on Java 25: turning on virtual threads](https://dev.to/lostworldglobal/spring-boot-42-on-java-25-what-actually-changes-when-you-turn-on-virtual-threads-gl2) (2027-01-01) |
| `java-testing-e2e.md` | 3/3 | refuted (outdated) | trimmed | Recommends seleniarm/standalone-chromium, which has not been updated in over two years since Selenium merged it into official multi-arch images; pins Selenide 7.2.2; registers JavaTimeModule, which no longer exists under Jackson 3 in Spring Boot 4. | [grails-core PR #16626: Selenium arm64 images](https://github.com/apache/grails-core/pull/16626) (2027-01-01)<br>[Spring Boot 4 and Jackson 3: the changes that break your build first](https://dev.to/tutorialsmania/spring-boot-4-and-jackson-3-the-changes-that-break-your-build-first-1ehl) (2027-01-01) |
| `java-testing-http.md` | 3/3 | refuted (outdated) | merged into java-testing-philosophy.md and packs/uf-spring-boot/knowledge/spring-boot-testing.md | Built on TestRestTemplate, which moved to the spring-boot-resttestclient module in Boot 4.0 and is deprecated in Boot 4.2 (GA 2026-11-19) in favor of RestTestClient; the page is also a code listing without stated practice. | [OWASP API1:2023 Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization) (2027-01-01) |
| `java-testing-integration.md` | 3/3 | refuted (outdated) | trimmed | Uses Testcontainers 1.x API (generic PostgreSQLContainer<?> and the deprecated org.testcontainers.containers.KafkaContainer with cp-kafka 7.5) which changed in Testcontainers 2.0; ddl-auto create-drop in tests bypasses Flyway/Liquibase, contradicting the migration-ownership practice; Podman env setup is a copy of the Testcontainers docs. | [spring-testing-skills: Testcontainers for JPA tests](https://github.com/spring-ai-community/spring-testing-skills/blob/main/skills/spring-jpa-testing/references/testcontainers.md) (2027-01-01)<br>[task-manager-api#83: stale context cache across container classes](https://github.com/mariohenriquep/task-manager-api/issues/83) (2027-01-01)<br>[velocity-api PR #125: singleton containers](https://github.com/jakub-jurkian/velocity-api/pull/125) (2027-01-01) |
| `java-testing-jdbc.md` | 3/3 | refuted (generic) | merged into java-testing-integration.md | Example tests of derived queries without flush/clear, so the persistence context can mask mapping bugs; no practice, reason or trade-off is stated. The spring-boot-testing page already states the better practice. | [Spring transaction management in tests](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html) (2027-01-01)<br>[Spring Boot 4.0 Testcontainers support](https://docs.spring.io/spring-boot/4.0/reference/testing/testcontainers.html) (2027-01-01) |
| `java-testing-kafka.md` | 3/3 | refuted (disagreement) | deleted | An autowired shared KafkaConsumer subscribed in @BeforeEach and an assertion on the first polled record make tests order-dependent and able to pass on another test's event; a senior would require a per-test consumer group or key filtering. |  |
| `java-testing-maven.md` | 3/3 | refuted (outdated) | merged into java-build.md | Lists Testcontainers 1.x artifact ids (postgresql, kafka, junit-jupiter) that do not exist in 2.x, pins WireMock 3.3.1 and JaCoCo 0.8.12, and uses -XX:+EnableDynamicAgentLoading to silence agent warnings where Mockito recommends loading its agent with -javaagent; most of the rest is plugin XML that Context7 serves. | [Maven Failsafe Plugin](https://maven.apache.org/surefire/maven-failsafe-plugin/) (2027-01-01)<br>[JaCoCo prepare-agent](https://www.jacoco.org/jacoco/trunk/doc/prepare-agent-mojo.html) (2027-01-01) |
| `java-testing-mockito.md` | 3/3 | refuted (disagreement) | merged into java-testing-philosophy.md | Frames mock tests as a way to reach coverage and asserts on save() call counts and argThat matchers; the notification-failure test asserts only that a mock was called. This is the interaction-heavy style current guidance (including spring-boot-testing in this same batch) warns against. | [spring-testing-skills: Testcontainers for JPA tests](https://github.com/spring-ai-community/spring-testing-skills/blob/main/skills/spring-jpa-testing/references/testcontainers.md) (2027-01-01) |
| `java-testing-philosophy.md` | 2/3 | refuted (disagreement) | condensed | The integration-first stance is sound, but the page prescribes mock unit tests specifically to reach 80/80 JaCoCo and happy-path-first ordering, and half the text is ASCII boxes and a Context7 call example; a senior would reject coverage-driven mock tests. | [spring-testing-skills: Testcontainers for JPA tests](https://github.com/spring-ai-community/spring-testing-skills/blob/main/skills/spring-jpa-testing/references/testcontainers.md) (2027-01-01)<br>[OWASP API1:2023 Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization) (2027-01-01) |
| `java-testing-structure.md` | 3/3 | refuted (generic) | deleted | Naming pattern, mandatory given/when/then comments, AssertJ and Allure annotations are team style, mostly restating AssertJ/Allure docs; they say nothing about how to test Java work correctly. |  |
| `java-testing-wiremock.md` | 3/3 | refuted (outdated) | deleted | Uses a fixed @WireMockTest(httpPort = 8089) on a Spring context, which collides under parallel runs and needs hardcoded client URLs; the official wiremock-spring-boot integration (@EnableWireMock, dynamic ports injected as properties) is current practice. The 5-second fixed delay also makes each timeout test slow. |  |

### uf-kotlin

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `kotlin-kit.md` | 3/3 | refuted (generic) | trimmed | Mostly generic (validate input at the boundary, prefer the wrapper, check linters are configured) and detection notes for the pack; no reason or trade-off given. | [kotlinx.coroutines #1814: runCatching that rethrows CancellationException (open, comment Dec 2026)](https://github.com/Kotlin/kotlinx.coroutines/issues/1814) (2027-01-01)<br>[detekt coroutines rules: SuspendFunSwallowedCancellation](https://detekt.dev/docs/rules/coroutines/) (2027-01-01)<br>[detekt default config on main (2.0.0-alpha.8): SuspendFunSwallowedCancellation active: false](https://raw.githubusercontent.com/detekt/detekt/main/detekt-core/src/main/resources/default-detekt-config.yml) (2027-01-01) |
| `kotlin-testing.md` | 3/3 | refuted (paraphrase) | trimmed | The Kotlin-specific content (shared test scheduler, advancing virtual time) is what the kotlinx-coroutines-test README and Android guide state; the Gradle paragraph is generic. The known trap (advanceTimeBy does not run tasks scheduled exactly at the deadline without runCurrent) is missing. | [kotlinx.coroutines #3919: Discourage manual execution control in the test framework (open)](https://github.com/Kotlin/kotlinx.coroutines/issues/3919) (2027-01-01)<br>[Now in Android architecture: tests use no mocking libraries](https://github.com/android/nowinandroid/blob/main/docs/ArchitectureLearningJourney.md) (2027-01-01) |

### uf-ktor

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `ktor-kit.md` | 3/3 | refuted (generic) | merged into packs/uf-ktor/knowledge/ktor-testing.md | Thin routes delegating to services, centralized auth/error handling and closing clients apply to any web framework; the Netty/CIO line gives no criterion. |  |
| `ktor-testing.md` | 3/3 | refuted (generic) | condensed | Asserting status/body/headers and covering bad input is generic; it misses the Ktor-specific trap that externalServices mocks only work if the app's HttpClient comes from the test's createClient, otherwise a plain HttpClient() calls the real network. | [KTOR-4748: TestApplicationEngine HttpClient closed after first test, maintainer fix: pass client as parameter](https://youtrack.jetbrains.com/issue/KTOR-4748) (2027-01-01) |

### uf-laravel

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `laravel-layout.md` | 1/3 | survives | deleted (paraphrase/generic) | Validation at the HTTP boundary (form requests), policies, the same authorization in queued paths, provider bindings and env() only inside config files because config:cache stops loading .env are current Laravel practice with the reason stated. |  |
| `laravel-persistence.md` | 0/3 | survives | merged into packs/uf-laravel/knowledge/laravel-testing.md (after_commit default only) | Tenant scoping, surfacing N+1 with multi-parent lists, after-commit dispatch with identifiers and duplicate-delivery tests are current Laravel practice with reasons. |  |
| `laravel-testing.md` | 1/3 | survives | trimmed | Feature tests through middleware with guest/forbidden/authorized cases, a separate real sign-in test because actingAs bypasses auth, Pint --test in CI and Larastan via vendor/larastan/larastan/extension.neon are current. | [Laravel skeleton config/queue.php (after_commit false)](https://github.com/laravel/laravel/blob/12.x/config/queue.php) (2027-01-01)<br>[Laravel HTTP tests (actingAs)](https://github.com/laravel/docs/blob/13.x/http-tests.md) (2027-01-01)<br>[Larastan README](https://github.com/larastan/larastan) (2027-01-01) |

### uf-nestjs

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `nestjs-guards.md` | 0/3 | survives | trimmed | Booting the real root module with global guards, overriding only the identity provider, the anonymous/reader/writer/public matrix, and keeping a real sign-in for release are concrete Nest testing practice that the docs do not spell out; consistent with NestJS 12 (released 2026-08-27). | [NestJS v12.0.0 release: Vitest default for ESM, Jest for CommonJS](https://github.com/nestjs/nest/releases/tag/v12.0.0) (2027-01-01)<br>[Trilon: Introducing NestJS Authentication and Authorization (2026-11-18)](https://trilon.io/blog/introducing-nestjs-authentication-and-authorization) (2027-01-01) |

### uf-nextjs

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `nextjs-testing.md` | 0/3 | survives | trimmed | Paragraphs 1 and 2 (Playwright against the production build for async Server Components, the navigate-back-and-reload invalidation check, one record per parallel test) are current and specific. Paragraph 3 is close to release-note paraphrase but still a live trap (Next.js 16 removed `next lint` and build no longer lints); paragraph 4 is mostly pack routing and could be trimmed. | [Next.js 16 (2025-10-21)](https://nextjs.org/blog/next-16) (2027-01-01)<br>[Next.js 16 upgrade: routing and caching changes (updateTag, refresh)](https://nextjs.org/docs/app/guides/upgrading/version-16) (2027-01-01)<br>[Playwright reporters (JUnit outputFile)](https://playwright.dev/docs/test-reporters) (2027-01-01) |

### uf-php

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `php-layout.md` | 1/3 | survives | deleted (paraphrase/generic) | PSR-4 alignment, thin web/CLI entry points over shared services, declared ext-* requirements, committed lockfile and composer audit with review are current. Note Composer now can block advisories at resolution (policy.advisories.block), which complements audit. |  |
| `php-testing.md` | 3/3 | refuted (paraphrase) | trimmed | PHPUnit flags (--stop-on-failure, --log-junit) and generic test isolation advice; no PHP-specific default such as Pest vs PHPUnit or strict config attributes. | [PR 50: PHPUnit 12 no longer reads @dataProvider and @after (2026-11)](https://github.com/51Degrees/pipeline-php-cloudrequestengine/pull/50) (2027-01-01)<br>[PHPUnit issue 6252: DataProvider attribute without use import](https://github.com/sebastianbergmann/phpunit/issues/6252) (2027-01-01)<br>[rector-phpunit sets](https://github.com/rectorphp/rector-phpunit) (2027-01-01) |
| `php-types.md` | 1/3 | survives | deleted (generic) | Validating before hydrating typed objects, preserving missing vs null vs zero, integer minor units with currency, native types first and PHPDoc for list/array-shape detail checked by PHPStan is current PHP practice. |  |

### uf-pydata

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `pydata-replay.md` | 0/3 | survives | trimmed | Correct on pandas 3.0 (released 2026-01-21) Copy-on-Write making chained assignment a no-op, and fresh-kernel execution plus stripped sources and tolerance-based (not bitwise) device replay are the current notebook and PyTorch practice. | [pandas: Copy-on-Write migration guide (ChainedAssignmentError warning, only one object updated)](https://pandas.pydata.org/docs/user_guide/migration.html) (2027-01-01)<br>[InfoQ: Pandas 3.0 Introduces Default String Dtype and Copy-on-Write](https://www.infoq.com/news/2026/02/pandas-library/) (2027-01-01)<br>[nbstripout](https://github.com/kynan/nbstripout) (2027-01-01) |

### uf-pyspark

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `pyspark-partitions.md` | 0/3 | survives | trimmed | Explicit schemas, multiset comparison plus separate schema/nullability checks (assertDataFrameEqual ignores nullability and row order by default), exact decimal comparison, deterministic window tie breakers and a staged single-partition idempotency check are current; cite the latest docs (4.3.0) rather than 4.0.1. | [Best practices for PySpark DataFrame comparison testing](https://codecut.ai/best-practices-for-pyspark-dataframe-comparison-testing/) (2027-01-01)<br>[Spark configuration (spark.sql.sources.partitionOverwriteMode)](https://spark.apache.org/docs/latest/configuration.html) (2027-01-01) |

### uf-python

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `python-patterns-concurrency.md` | 1/3 | survives | trimmed | Sections 36 to 53 state stack-specific production practice with reasons (blocking calls in async def, AnyIO threadpool of 40, to_thread, singleton clients in lifespan, timeouts, CancelledError, strong refs for create_task, contextvars) that no single library doc gives. Sections 54 and 55 are outdated or broken and must be fixed: uvicorn.workers is deprecated, FastAPI advises one Uvicorn process per container on Kubernetes, fastapi-limiter 0.2 removed FastAPILimiter.init, pybreaker's decorator on an async def records success before the await (Tornado-only async), Motor is past EOL. | [Ruff rules (ASYNC, G004, B904, BLE001, S110)](https://docs.astral.sh/ruff/rules/) (2027-01-01)<br>[FastAPI tips (Kludex, Starlette maintainer)](https://github.com/Kludex/fastapi-tips) (2027-01-01)<br>[pybreaker README: async support only for Tornado](https://github.com/danielfm/pybreaker) (2027-01-01) |
| `python-patterns-data.md` | 0/3 | survives | merged into python-patterns-typing.md | States a current, stack-specific default with reasons: frozen+slots+kw_only dataclasses for internal values, Pydantic only at I/O boundaries, StrEnum over magic strings. A senior would qualify that slots blocks cached_property and complicates inheritance, and the 30% memory figure is unsourced, but the practice holds. |  |
| `python-patterns-errors.md` | 3/3 | refuted (paraphrase) | trimmed | Most of the page (raise from, no bare except, no silent except Exception, no assert in production, ExceptionGroup syntax) is Python docs content already enforced by the Ruff rules the pack enables (B904, E722, BLE001, S110, S101). Only the hierarchy section adds a design choice. | [FastAPI best practices (module exceptions and error codes, Pydantic at the boundary)](https://github.com/zhanymkanov/fastapi-best-practices) (2027-01-01)<br>[Ruff rules (ASYNC, G004, B904, BLE001, S110)](https://docs.astral.sh/ruff/rules/) (2027-01-01)<br>[OpenTelemetry semantic conventions: events](https://opentelemetry.io/docs/specs/semconv/general/events/) (2027-01-01) |
| `python-patterns-fastapi.md` | 3/3 | refuted (paraphrase) | deleted | APIRouter, Pydantic validators, Depends with Annotated, lifespan and pydantic-settings are the FastAPI tutorial restated. Where it departs from the docs it is behind: response_model duplicated with return types, Field(...) for required fields, create_app factory where FastAPI now prefers a module-level app, and BaseHTTPMiddleware. | [FastAPI: Handling Errors](https://fastapi.tiangolo.com/tutorial/handling-errors/) (2027-01-01) |
| `python-patterns-idiom.md` | 3/3 | refuted (generic) | deleted | Comprehension flatness, match/case syntax and functools decorators are generic Python or doc paraphrase; the async section duplicates the concurrency page. The lru_cache example on a DB fetch (get_user_settings) is advice a senior would reject: it caches stale per-process data with no TTL or invalidation. | [asyncio: Coroutines and Tasks](https://docs.python.org/3/library/asyncio-task.html) (2027-01-01) |
| `python-patterns-io.md` | 3/3 | refuted (paraphrase) | deleted | pathlib methods and context managers are stdlib documentation, and Ruff PTH and SIM115 rules already enforce them. The example path.rglob('**/*.py') is redundant (rglob is already recursive). | [Ruff rules](https://docs.astral.sh/ruff/rules/) (2027-01-01) |
| `python-patterns-layout.md` | 1/3 | survives | condensed | src layout, one pyproject with PEP 735 dependency groups, a committed uv.lock and Ruff plus ty in the dev group is the current toolchain default, and ty reached a stable 1.0 on 2026-12-01. Two items should be qualified: Ruff docs say to use select ALL with discretion (new rules arrive on every upgrade, so pin Ruff), and coverage exclude_lines should be exclude_also. | [ty 1.0 release (2026-12-01), baseline for CI](https://astral.sh/blog/ty-1.0) (2027-01-01)<br>[PEP 723 inline script metadata block](https://peps.python.org/pep-0723/) (2027-01-01)<br>[Ruff rules (ASYNC, G004, B904, BLE001, S110)](https://docs.astral.sh/ruff/rules/) (2027-01-01) |
| `python-patterns-logging.md` | 1/3 | survives | merged into python-patterns-errors.md | Sets a clear default for the stack (structlog with bound context, JSON, snake_case event names) with the reason, and the stdlib fallback with lazy formatting. Matches structlog's own production guidance. |  |
| `python-patterns-typing.md` | 3/3 | refuted (disagreement) | trimmed | Mostly typing-module paraphrase (Final, Self, override, Literal, NewType). It mandates 'from __future__ import annotations in every file', which breaks runtime-annotation users (FastAPI, Pydantic, TYPE_CHECKING-only imports) and is deprecated since 3.14; it names pyright while the pack runs ty; '# type: ignore[reason]' is mypy syntax; and the Success/Failure dataclasses put a default field before a non-default one, which raises TypeError at import. | [ty 1.0 release (2026-12-01), baseline for CI](https://astral.sh/blog/ty-1.0) (2027-01-01)<br>[PEP 749: future import deprecation only after 3.13 EOL](https://peps.python.org/pep-0749/) (2027-01-01)<br>[functools.cached_property needs __dict__, fails with __slots__](https://docs.python.org/3/library/functools.html) (2027-01-01) |
| `python-testing-async.md` | 3/3 | refuted (outdated) | merged into python-testing-integration.md | It mixes pytest-asyncio auto mode with the anyio marker without choosing; the anyio example claims it runs on Trio while the fixture pins asyncio; and it omits loop_scope, the main pytest-asyncio 1.x pitfall for session-scoped async fixtures. FastAPI's docs test async apps with the anyio plugin. |  |
| `python-testing-ci.md` | 3/3 | refuted (paraphrase) | trimmed | Mostly plugin flags (pytest-cov, xdist, randomly, timeout, markers) from their docs, with stale details: exclude_lines, pyright in the gate while the pack uses ty, and '-p randomly' which is a no-op when the plugin is installed. | [pytest 9.0.0 release notes (strict mode, native TOML, subtests)](https://github.com/pytest-dev/pytest/releases/tag/9.0.0) (2027-01-01)<br>[pytest-randomly README: reseeds Faker and polyfactory default generator, works with xdist](https://github.com/pytest-dev/pytest-randomly) (2027-01-01)<br>[diff-cover README: origin/main default, unknown revision fix (12.1.3 on PyPI 2027-01-01)](https://github.com/Bachmann1234/diff_cover) (2027-01-01) |
| `python-testing-config.md` | 3/3 | refuted (outdated) | merged into python-testing-ci.md | pytest 9 (2025-11) replaced the listed flags with native [tool.pytest] and strict = true (which also enables strict parametrization ids). '-p no:cacheprovider' disables --lf/--ff, and the root conftest uses in-memory SQLite, contradicting the pack's own 'never use SQLite for Postgres' rule. |  |
| `python-testing-dependencies.md` | 3/3 | refuted (outdated) | merged into python-testing-config.md (list itself lives in python-patterns-layout.md test group) | A bare dependency list in [project.optional-dependencies] although the layout page uses PEP 735 dependency groups, freezegun as the default over time-machine, and no reason or trade-off for any choice. |  |
| `python-testing-fixtures.md` | 0/3 | survives | merged into python-testing-integration.md | The core practice holds and is stack-specific: session-scoped engine or container with per-test transaction rollback via join_transaction_mode='create_savepoint' (the SQLAlchemy 2.0 recipe), factory fixtures over fixture explosion, polyfactory for models. It should add loop_scope for session-scoped async fixtures under pytest-asyncio 1.x. |  |
| `python-testing-integration.md` | 0/3 | survives | trimmed | Real Postgres via testcontainers instead of SQLite, in-process FastAPI via httpx ASGITransport, and respx for third-party HTTP are current defaults with reasons. Details need updating: import from testcontainers.community.postgres, lifespan is not run by ASGITransport (use LifespanManager), and session-scoped async engines need loop_scope. | [FastAPI full-stack template tests: real Postgres, delete-based cleanup](https://raw.githubusercontent.com/fastapi/full-stack-fastapi-template/master/backend/tests/conftest.py) (2027-01-01)<br>[pytest-asyncio 'attached to a different loop' fix with loop_scope (2026-12-20)](https://dev.to/libme/pytest-asyncio-task-got-future-attached-to-a-different-loop-fixing-it-with-loopscope-or-2pdm) (2027-01-01)<br>[One event loop per async test is slow (updated 2026-10-18)](https://flakytest.dev/guides/pytest-asyncio-event-loop-scope/) (2027-01-01) |
| `python-testing-parametrize.md` | 3/3 | refuted (paraphrase) | merged into python-testing-structure.md | parametrize, pytest.param with ids and marks, stacking and indirect are the pytest docs restated; 'id is required' is now enforceable by pytest 9 strict_parametrization_ids rather than page prose. |  |
| `python-testing-philosophy.md` | 0/3 | survives | merged into python-testing-integration.md | Sets the strategy for this stack with reasons: real integration tests (httpx in-process, testcontainers) as the primary suite, protocol fakes and autospec mocks for branches, Hypothesis for invariants, and no performance asserts in pytest. It matches FastAPI's testing guidance and the SQLAlchemy test-transaction recipe. |  |
| `python-testing-property.md` | 3/3 | refuted (disagreement) | merged into python-testing-unit.md (one-line pointer) | Section 29 is a strategies API listing and 30 is settings syntax. The advice to commit .hypothesis/examples goes beyond the docs, which allow it only with an exact Hypothesis pin and recommend a shared network database instead. Per-test deadline=None ignores the built-in ci profile. |  |
| `python-testing-snapshot.md` | 3/3 | refuted (paraphrase) | merged into python-testing-structure.md | Two library usage snippets and their update commands; no trade-off (snapshots get rubber-stamped on update, volatile fields need masking). |  |
| `python-testing-structure.md` | 3/3 | refuted (generic) | merged into python-testing-unit.md | Naming scheme, Arrange-Act-Assert and assertion messages fit any stack; plain assert, pytest.raises and approx are pytest docs. Deeply nested test classes are uncommon in pytest practice. |  |
| `python-testing-test-data.md` | 3/3 | refuted (disagreement) | merged into python-testing-unit.md | Builder functions are a stack-agnostic pattern and overlap with the polyfactory factories on the fixtures page; the builder uses hash(uuid4()) for ids, which breaks reproducibility the Faker section asks for. |  |
| `python-testing-unit.md` | 0/3 | survives | trimmed | Autospec with spec_set, in-memory protocol fakes over mocks for owned dependencies, and mocks only for interaction checks and failure injection are current practice with reasons and a trade-off. The time section should default to time-machine instead of freezegun. | [Cosmic Python ch. 3: fakes over mocks](https://www.cosmicpython.com/book/chapter_03_abstractions.html) (2027-01-01)<br>[Adam Johnson: time-machine O(1), freezegun O(n) (2026-08-03)](https://adamj.eu/tech/2026/08/03/python-time-machine-o1-freezegun-on/) (2027-01-01)<br>[pytest-randomly README: reseeds Faker and polyfactory default generator, works with xdist](https://github.com/pytest-dev/pytest-randomly) (2027-01-01) |

### uf-rails

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `rails-testing.md` | 0/3 | survives | trimmed | Request tests for escaping, browser tests only for Turbo behaviour, and explicitly running system tests in the release run reflect Rails 8.1 no longer generating system tests and its CI config. | [Rails 8.1 release](https://rubyonrails.org/2025/10/22/rails-8-1) (2027-01-01)<br>[Rails 8.1 generated config/ci.rb (system tests commented out)](https://github.com/rails/rails/blob/8-1-stable/railties/lib/rails/generators/rails/app/templates/config/ci.rb.tt) (2027-01-01)<br>[Minitest History: 6.0.0 plugin loading is opt-in](https://raw.githubusercontent.com/minitest/minitest/master/History.rdoc) (2027-01-01) |

### uf-react-native

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `react-native-testing.md` | 0/3 | survives | deleted | Specific split between jest-expo plus RNTL for permission state transitions and Maestro on release builds for the system prompt and Settings return, with the cost trade-off; matches Expo's current testing guidance. |  |
| `react-native-updates.md` | 0/3 | survives | condensed | Fingerprint versus app-version runtime policy is framed as a conditional default with the trade-off, which fits 2026 practice; note that Expo's deploy docs still call appVersion the recommended default and fingerprint experimental, so the page's conditional wording is the right one. Staged rollout with per-update metrics and rollback data compatibility is current. | [Expo: Deploy updates (appVersion recommended, fingerprint experimental)](https://docs.expo.dev/eas-update/deployment/) (2027-01-01)<br>[EAS Update OTA Strategy in 2026 (2026-06-09)](https://www.72technologies.com/blog/eas-update-ota-strategy-channels-rollouts-rollbacks) (2027-01-01) |

### uf-react

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `react-patterns-core.md` | 0/3 | survives | trimmed (ensureQueryData replaced by queryClient.query: outdated) | Concrete React practice with reasons and trade-offs: separate draft and saved lifetimes, key the form by ID, escalate from local state to React Hook Form plus Zod, keep server data out of Zustand, test the composed form through user input. Matches current React and shadcn/ui guidance. | [TkDodo (TanStack Query maintainer): React Query and Forms](https://tkdodo.eu/blog/react-query-and-forms) (2027-01-01)<br>[React Hook Form useForm: values and resetOptions (current behaviour)](https://react-hook-form.com/docs/useform) (2027-01-01)<br>[TkDodo: Reliable Query Prefetching (2026-08-18)](https://tkdodo.eu/blog/reliable-query-prefetching-with-tanstack-router) (2027-01-01) |
| `react-patterns-nextjs.md` | 0/3 | survives | deleted | Narrow client boundary, treating client props as a public response, children-as-server-content and rechecking authorization beside the write are current App Router practice; the cross-account mutation test adds value beyond the docs. |  |
| `react-patterns-vite.md` | 0/3 | survives | merged into react-patterns-core.md | URL state, loader-first fetching warmed into TanStack Query with a shared key, the out-of-order response test, the SPA host fallback check and `tsc -b` for project references are current and specific, with trade-offs stated. |  |

### uf-ruby

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `ruby-release.md` | 0/3 | survives | condensed | Separating Bundler upgrades from gem updates, reviewing Bundler 4 checksums (new locks only), platforms in the lock, frozen CI bundle and per-worker JUnit paths are current and reasoned. | [Upgrade to RubyGems and Bundler 4](https://blog.rubygems.org/2025/12/03/upgrade-to-rubygems-bundler-4.html) (2027-01-01)<br>[bundler-audit README](https://github.com/rubysec/bundler-audit) (2027-01-01)<br>[rspec_junit_formatter](https://github.com/sj26/rspec_junit_formatter) (2027-01-01) |

### uf-rust

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `rust-conventions.md` | 0/3 | survives | condensed | SAFETY comments on minimal unsafe blocks, workspace-inherited deps and a deny.toml reviewed by the team are current Rust practice with reasons; the B11 conflict note is useful. | [Ultra Flow backlog: B11 code without comments (repo, local copy)](https://github.com/a-simeshin/ultra_flow/blob/main/docs/backlog.md) (2027-01-01)<br>[cargo-deny README (advisories check)](https://github.com/EmbarkStudios/cargo-deny) (2027-01-01)<br>[cargo-audit README](https://github.com/rustsec/rustsec/tree/main/cargo-audit) (2027-01-01) |
| `rust-testing.md` | 3/3 | refuted (disagreement) | condensed | Telling agents to avoid unwrap in tests runs against common Rust practice: panicking is how tests fail, and Clippy offers allow-unwrap-in-tests for exactly this; the rest is nextest config paraphrase and a pack-scanner note. | [Clippy lint list (await_holding_lock suspicious, allow-unwrap-in-tests)](https://rust-lang.github.io/rust-clippy/master/index.html) (2027-01-01)<br>[nextest JUnit support](https://nexte.st/docs/machine-readable/junit/) (2027-01-01) |

### uf-shell

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `shell-conventions.md` | 0/3 | survives | merged into packs/uf-shell/knowledge/shell-toolchain.md (B11 comment rules only) | Quoting and array-built argument lists in Bash, and objects-on-success-stream in PowerShell, are current practice with stated reasons specific to each shell. |  |
| `shell-testing.md` | 0/3 | survives | deleted (generic) | Per-test temp dirs, asserting status and output separately, and checking pipeline objects rather than host output in Pester are stack-specific and match current Bats/Pester guidance. |  |
| `shell-toolchain.md` | 3/3 | refuted (paraphrase) | trimmed | Largely a tool list and pack-selection rules (Windows selects Pester) rather than engineering practice; ShellCheck/shfmt/Bats and PSScriptAnalyzer are documented defaults. | [Google Shell Style Guide](https://google.github.io/styleguide/shellguide.html) (2027-01-01)<br>[Pester installation (Windows ships 3.4.0)](https://pester.dev/docs/introduction/installation) (2027-01-01)<br>[Ultra Flow backlog: B11 code without comments (repo, local copy)](https://github.com/a-simeshin/ultra_flow/blob/main/docs/backlog.md) (2027-01-01) |

### uf-spring-boot

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `spring-boot-kit.md` | 0/3 | survives | merged into spring-boot-testing.md | Feature packages with narrow boundaries, MVC as the default for blocking JPA with a measurable condition for WebFlux, explicit projections and selective Lombok on entities are current practice with reasons and trade-offs. Minor qualification: for package-per-feature, Spring Modulith's ApplicationModules.verify() is now the common first check, with ArchUnit for custom rules. | [ArchUnit releases (1.5.1)](https://github.com/TNG/ArchUnit/releases) (2027-01-01) |
| `spring-boot-testing.md` | 0/3 | survives | condensed | Cross-identity authorization tests, production engine via @ServiceConnection, flush-and-clear, treating a mocked repository as a coverage gap, and expand/contract migrations tested on old data are current practice with stated reasons and costs. | [OWASP API1:2023 Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization) (2027-01-01)<br>[Glance zero-downtime database upgrades](https://docs.openstack.org/glance/latest/admin/zero-downtime-db-upgrade.html) (2027-01-01)<br>[Martin Fowler: Parallel Change](https://martinfowler.com/bliki/ParallelChange.html) (2027-01-01) |

### uf-svelte

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `svelte-testing.md` | 0/3 | survives | condensed | Choosing the test boundary by where the bug lives (SSR HTML, concurrent requests, client navigation, component binding) matches SvelteKit's shared-state warnings and the Vitest 4 Browser Mode plus vitest-browser-svelte practice. | [Sveltest migration guide (vitest-browser-svelte)](https://sveltest.dev/docs/migration-guide) (2027-01-01) |

### uf-swift

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `swift-isolation.md` | 0/3 | survives | trimmed | Main actor by default for UI targets, checking per-target isolation when moving code into packages, the SE-0461 trap that an async decoder still runs on the caller's actor, moving measured CPU work off explicitly, and the overlapping-refresh reentrancy test are current Swift 6.2 practice. Could name `@concurrent` and `nonisolated` models explicitly. | [SE-0466 (implemented in Swift 6.2, default nonisolated)](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0466-control-default-actor-isolation.md) (2027-01-01)<br>[Michael Tsai: Swift 6.2 Approachable Concurrency](https://mjtsai.com/blog/2025/11/03/swift-6-2-approachable-concurrency/) (2027-01-01)<br>[Swift 6.2 Released](https://www.swift.org/blog/swift-6.2-released/) (2027-01-01) |

### uf-swiftui

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `swiftui-updates.md` | 0/3 | survives | deleted | Reading fast-changing values in the smallest view, stable identity, row-private transient state versus parent-owned selection, and measuring with the Instruments 26 SwiftUI instrument (cause and effect versus long body updates) before splitting views is current SwiftUI practice. |  |

### uf-symfony

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `symfony-persistence.md` | 0/3 | survives | merged into packs/uf-symfony/knowledge/symfony-testing.md (entity manager clear trap only) | Transaction boundary in the service, reviewing Doctrine migrations, identifiers through Messenger with reload, and idempotency keys recorded with the write match current Symfony guidance. |  |
| `symfony-services.md` | 2/3 | refuted (disagreement) | deleted | Constructor injection and aliases paraphrase the autowiring docs, and 'components can have different versions' contradicts the norm of pinning all symfony/* to one minor via extra.symfony.require. |  |
| `symfony-testing.md` | 3/3 | refuted (disagreement) | condensed | Running PHPStan and Psalm side by side on the same roots is mostly redundant; the common Symfony default is PHPStan with phpstan-symfony, Psalm only for taint analysis. | [Symfony testing docs (loginUser TestBrowserToken)](https://github.com/symfony/symfony-docs/blob/8.0/testing.rst) (2027-01-01)<br>[Doctrine ORM unit of work and identity map](https://www.doctrine-project.org/projects/doctrine-orm/en/current/reference/unitofwork.html) (2027-01-01)<br>[phpstan-symfony README (containerXmlPath)](https://github.com/phpstan/phpstan-symfony) (2027-01-01) |

### uf-terraform

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `terraform-conventions.md` | 0/3 | survives | merged into packs/uf-terraform/knowledge/terraform-testing.md (scanner choice and .tofu trap only) | Committing .terraform.lock.hcl, backend-less init for validation, TFLint plus Trivy (tfsec successor) plus Checkov with narrow documented exclusions is current practice. |  |
| `terraform-testing.md` | 3/3 | refuted (outdated) | condensed | States Terraform 1.9 and later can write JUnit directly; -junit-xml was alpha-only experimental until it became GA in Terraform 1.11.0 (2025-02-27). The OpenTofu half is pack wiring, though correct that tofu test still lacks native JUnit. | [Terraform 1.7 changelog (test mocks)](https://github.com/hashicorp/terraform/blob/v1.7/CHANGELOG.md) (2027-01-01)<br>[Terraform 1.11 changelog (-junit-xml GA)](https://github.com/hashicorp/terraform/blob/v1.11/CHANGELOG.md) (2027-01-01)<br>[OpenTofu PR 4760: JUnit XML output for tofu test (open)](https://github.com/opentofu/opentofu/pull/4760) (2027-01-01) |

### uf-tokio

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `tokio-kit.md` | 0/3 | survives | merged into packs/uf-tokio/knowledge/tokio-testing.md (sqlx/reqwest trap only) | Thin axum handlers with tower middleware, thiserror vs anyhow split, tracing without secrets and never holding an sqlx transaction across an outbound reqwest call are current community defaults with reasons. |  |
| `tokio-testing.md` | 2/3 | refuted (paraphrase) | condensed | Paused clock and blocking std::thread::sleep restate the Tokio testing topic and tutorial; no recommended default (start_paused, test-util feature) or trade-off beyond the docs. | [tokio issue 8232: start_paused measured wrong timeout](https://github.com/tokio-rs/tokio/issues/8232) (2027-01-01)<br>[tokio::time::pause (auto-advance)](https://docs.rs/tokio/latest/tokio/time/fn.pause.html) (2027-01-01)<br>[Clippy lint list (await_holding_lock suspicious, allow-unwrap-in-tests)](https://rust-lang.github.io/rust-clippy/master/index.html) (2027-01-01) |

### uf-typescript

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `typescript-patterns-layout.md` | 3/3 | refuted (disagreement) | condensed | The core recommendation (TypeScript 7 means switching lint to Biome) is not what the community does: the common route is to keep typescript-eslint and install TypeScript 6 side by side through an npm alias, because typed lint rules have no Biome equivalent. The page is also outdated on the API: TypeScript 7.1 (2026-12-17) ships a new API and typescript-eslint has native TS7 support in review. Much of the rest is pack routing (what the pack treats as failure, which validator it replaces), not stack practice. | [vite #17585: tsc --noEmit does not detect issues in react-ts template (maintainer: use tsc -b)](https://github.com/vitejs/vite/issues/17585) (2027-01-01)<br>[typescript-eslint #10940: TypeScript 7 support (closed 2026-12-24, experimental native backend)](https://github.com/typescript-eslint/typescript-eslint/issues/10940) (2027-01-01)<br>[NestJS v12.0.0 release: Vitest default for ESM, Jest for CommonJS](https://github.com/nestjs/nest/releases/tag/v12.0.0) (2027-01-01) |
| `typescript-patterns-typing.md` | 3/3 | refuted (paraphrase) | trimmed | Validate-at-the-boundary and exhaustive tagged unions are textbook TypeScript advice with no trade-off or default library choice; the directive list and the jsdoc paragraph are pack rules (B11) rather than engineering practice, and the @ts-expect-error preference is what the TypeScript handbook and typescript-eslint's ban-ts-comment already say. | [Standard Schema (Zod, Valibot, ArkType implement it)](https://standardschema.dev/) (2027-01-01)<br>[open-mercato #11761: CSP blocked eval from zod probe (2026-12-05)](https://github.com/open-mercato/open-mercato/issues/11761) (2027-01-01)<br>[preact-components #2393: arktype CSP eval violation (2026-12-24)](https://github.com/spy4x/preact-components/issues/2393) (2027-01-01) |
| `typescript-testing-structure.md` | 3/3 | refuted (generic) | merged into typescript-patterns-layout.md | Paragraphs 1 and 2 (no fixed sleeps, control the clock, avoid over-mocking, replace console.log with assertions) fit any language; paragraph 3 paraphrases Vitest reporter and jest-junit configuration that Context7 serves, plus pack command routing. |  |

### uf-vue

| Page | Refuted by | Verdict | Outcome | Reason | Sources (checked) |
|---|---|---|---|---|---|
| `vue-cart.md` | 0/3 | survives | deleted | Props down events up, composable before Pinia with the sign-out reset cost, no server singletons, one data key including currency, mounted tests with rejection and a two-session hydration check: specific and current for Vue 3 and Nuxt 4. |  |

