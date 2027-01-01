---
type: Reference
title: "Browser tests and test data builders"
topic: java-testing-e2e
version: 1
tags: [java, java17, java25, testing, e2e, frontend]
---
# Part 4: UI/E2E Testing (Selenide + Testcontainers)

## 13. Base E2E Test Class

For frontend projects, run E2E tests with **Selenide** and **BrowserWebDriverContainer**.

```java
/**
 * Base class for E2E tests.
 * Launch a headless browser in a Docker or Podman container.
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Testcontainers
@ActiveProfiles("test")
public abstract class BaseE2ETest {

    /** Spring Boot assigns the application port at startup. */
    @LocalServerPort
    protected int port;

    /**
     * Containerized browser.
     * seleniarm: for ARM64 (Apple M1/M2/M3).
     * VNC available on port 5900 for debugging.
     */
    @Container
    static BrowserWebDriverContainer<?> browser = new BrowserWebDriverContainer<>(
            DockerImageName.parse("seleniarm/standalone-chromium:latest")
                .asCompatibleSubstituteFor("selenium/standalone-chrome"))
        .withCapabilities(chromeOptions());

    /** Chrome options for headless mode. */
    private static ChromeOptions chromeOptions() {
        ChromeOptions options = new ChromeOptions();
        options.addArguments(
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--disable-gpu",
            "--window-size=1920,1080"
        );
        return options;
    }

    @BeforeAll
    static void setupSelenide() {
        // Connect Selenide to the browser in the container
        Configuration.remote = browser.getSeleniumAddress().toString();

        // Allure integration for screenshots
        SelenideLogger.addListener("AllureSelenide",
            new AllureSelenide()
                .screenshots(true)
                .savePageSource(true)
        );
    }

    @BeforeEach
    void setupBaseUrl() {
        // host.containers.internal: for Podman (localhost does not work inside the container)
        Configuration.baseUrl = "http://host.containers.internal:" + port;

        // Timeouts
        Configuration.timeout = 10_000;
        Configuration.pageLoadTimeout = 30_000;
    }

    @AfterAll
    static void tearDown() {
        SelenideLogger.removeListener("AllureSelenide");
    }
}
```

### Key points

| Aspect | Solution |
|--------|---------|
| **ARM64 Mac** | `seleniarm/standalone-chromium` instead of `selenium/standalone-chrome` |
| **Podman** | `host.containers.internal` instead of `localhost` |
| **Headless** | `--no-sandbox`, `--disable-gpu`, `--disable-dev-shm-usage` |
| **Allure** | `AllureSelenide` for screenshots and page source |

## 14. E2E Test Example

```java
@Epic("UI")
@Feature("Catalog")
class CatalogPageIT extends BaseE2ETest {

    @Nested
    @DisplayName("Product catalog")
    class CatalogTests {

        @Test
        @Story("Load the catalog")
        @Severity(SeverityLevel.CRITICAL)
        void catalogPage_loadsSuccessfully() {
            // when
            open("/catalog");

            // then
            $("h1").shouldHave(text("Catalog"));
            $$(".product-card").shouldHave(sizeGreaterThan(0));
        }

        @Test
        @Story("Search for products")
        void searchProduct_findsMatchingItems() {
            // given
            open("/catalog");

            // when
            $("[data-testid='search-input']").setValue("Java");
            $("[data-testid='search-button']").click();

            // then
            $$(".product-card").shouldHave(sizeGreaterThan(0));
            $$(".product-card").first()
                .shouldHave(text("Java"));
        }

        @Test
        @Story("Filtering")
        void filterByCategory_showsOnlyMatchingProducts() {
            // given
            open("/catalog");

            // when
            $("[data-testid='category-filter']").click();
            $("[data-value='programming']").click();

            // then
            $$(".product-card").forEach(card ->
                card.$(".category").shouldHave(text("Programming"))
            );
        }
    }

    @Nested
    @DisplayName("Product card")
    class ProductCardTests {

        @Test
        @Story("Open a product")
        void clickOnProduct_opensProductPage() {
            // given
            open("/catalog");
            String productName = $$(".product-card").first()
                .$(".product-name").getText();

            // when
            $$(".product-card").first().click();

            // then
            $("h1").shouldHave(text(productName));
            $(".product-details").shouldBe(visible);
        }

        @Test
        @Story("Add to cart")
        void addToCart_updatesCartBadge() {
            // given
            open("/catalog");

            // when
            $$(".product-card").first()
                .$("[data-testid='add-to-cart']").click();

            // then
            $("[data-testid='cart-badge']").shouldHave(text("1"));
        }
    }
}
```

## 15. E2E with authentication

```java
@Epic("UI")
@Feature("My account")
class UserProfileIT extends BaseE2ETest {

    @BeforeEach
    void login() {
        open("/login");
        $("[data-testid='email']").setValue("test@example.com");
        $("[data-testid='password']").setValue("password123");
        $("[data-testid='login-button']").click();

        // Wait for the redirect after successful authentication
        $("h1").shouldHave(text("My account"));
    }

    @Test
    @Story("User profile")
    void userProfile_showsUserData() {
        // then
        $("[data-testid='user-email']").shouldHave(text("test@example.com"));
        $("[data-testid='user-name']").shouldBe(visible);
    }

    @Test
    @Story("Edit profile")
    void editProfile_savesChanges() {
        // when
        $("[data-testid='edit-profile']").click();
        $("[data-testid='user-name-input']").setValue("New Name");
        $("[data-testid='save-button']").click();

        // then
        $(".success-message").shouldBe(visible);
        $("[data-testid='user-name']").shouldHave(text("New Name"));
    }
}
```

## 16. Page Objects (optional)

```java
/** Page Object for the catalog page. */
public class CatalogPage {

    public static void open() {
        Selenide.open("/catalog");
    }

    public static SelenideElement searchInput() {
        return $("[data-testid='search-input']");
    }

    public static SelenideElement searchButton() {
        return $("[data-testid='search-button']");
    }

    public static ElementsCollection productCards() {
        return $$(".product-card");
    }

    @Step("Search for products: {query}")
    public static void search(String query) {
        searchInput().setValue(query);
        searchButton().click();
    }

    @Step("Filter by category: {category}")
    public static void filterByCategory(String category) {
        $("[data-testid='category-filter']").click();
        $("[data-value='" + category + "']").click();
    }
}
```

Usage:
```java
@Test
void searchProduct_findsItems() {
    CatalogPage.open();
    CatalogPage.search("Java");
    CatalogPage.productCards().shouldHave(sizeGreaterThan(0));
}
```

## 17. Dependencies for E2E

```xml
<!-- Selenide -->
<dependency>
    <groupId>com.codeborne</groupId>
    <artifactId>selenide</artifactId>
    <version>7.2.2</version>
    <scope>test</scope>
</dependency>

<!-- Testcontainers Selenium -->
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>selenium</artifactId>
    <scope>test</scope>
</dependency>

<!-- Allure Selenide -->
<dependency>
    <groupId>io.qameta.allure</groupId>
    <artifactId>allure-selenide</artifactId>
    <version>${allure.version}</version>
    <scope>test</scope>
</dependency>
```

## 18. Docker Images for different platforms

```java
// Detect the architecture at runtime
private static DockerImageName getBrowserImage() {
    String arch = System.getProperty("os.arch").toLowerCase();

    if (arch.contains("aarch64") || arch.contains("arm")) {
        // ARM64: Apple M1/M2/M3, Linux ARM
        return DockerImageName.parse("seleniarm/standalone-chromium:latest")
            .asCompatibleSubstituteFor("selenium/standalone-chrome");
    } else {
        // x86_64: Intel/AMD
        return DockerImageName.parse("selenium/standalone-chrome:latest");
    }
}

@Container
static BrowserWebDriverContainer<?> browser = new BrowserWebDriverContainer<>(getBrowserImage())
    .withCapabilities(chromeOptions());
```

---

# Part 5: Test Data Builders

## 19. Reusable builders

```java
/**
 * Builders for test data.
 * Use a separate class for reuse.
 */
public final class TestDataBuilders {

    private TestDataBuilders() {}

    // ─────────────────────────────────────────────────────────────
    // Orders
    // ─────────────────────────────────────────────────────────────

    /** Build a valid order creation request. */
    public static CreateOrderRequest createValidRequest() {
        return CreateOrderRequest.builder()
            .customerId("customer-" + UUID.randomUUID())
            .items(List.of(
                new ItemDto("product-1", BigDecimal.valueOf(100)),
                new ItemDto("product-2", BigDecimal.valueOf(200))
            ))
            .build();
    }

    /** Build a test order with default values. */
    public static Order createTestOrder() {
        return Order.builder()
            .id("order-" + UUID.randomUUID())
            .customerId("customer-1")
            .status(OrderStatus.CREATED)
            .total(BigDecimal.valueOf(300))
            .items(List.of(createTestItem()))
            .createdAt(Instant.now())
            .build();
    }

    /** Build an order with the given status. */
    public static Order createOrderWithStatus(final OrderStatus status) {
        return createTestOrder().toBuilder()
            .status(status)
            .build();
    }

    /** Build an order for the given customer. */
    public static Order createOrderForCustomer(final String customerId) {
        return createTestOrder().toBuilder()
            .customerId(customerId)
            .build();
    }

    /** Build an order with the given amount. */
    public static Order createOrderWithTotal(final String customerId, final BigDecimal total) {
        return createTestOrder().toBuilder()
            .customerId(customerId)
            .total(total)
            .build();
    }

    /** Build a shipped order (for cancellation tests). */
    public static Order createShippedOrder() {
        return createOrderWithStatus(OrderStatus.SHIPPED);
    }

    // ─────────────────────────────────────────────────────────────
    // Items
    // ─────────────────────────────────────────────────────────────

    /** Build a test product. */
    public static ItemDto createTestItem() {
        return new ItemDto("product-" + UUID.randomUUID(), BigDecimal.valueOf(100));
    }

    /** Build a valid product. */
    public static ItemDto createValidItem() {
        return createTestItem();
    }

    // ─────────────────────────────────────────────────────────────
    // JSON helpers
    // ─────────────────────────────────────────────────────────────

    private static final ObjectMapper MAPPER = new ObjectMapper()
        .registerModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

    /** Convert an object to JSON. */
    @SneakyThrows
    public static String toJson(final Object obj) {
        return MAPPER.writeValueAsString(obj);
    }
}
```

Usage in tests:
```java
import static com.example.TestDataBuilders.*;

class OrderServiceTest {

    @Test
    void createOrder_success() {
        // given
        final CreateOrderRequest request = createValidRequest();

        // when
        final Order result = orderService.createOrder(request);

        // then
        assertThat(result).isNotNull();
    }
}
```
