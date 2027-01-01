---
type: Reference
title: "Named constants and resource management"
topic: java-patterns-java17-2
version: 1
tags: [java, java17, java25, code]
---
## 14. Named Constants

No magic numbers/strings.

```java
// BAD: Magic values
if (retryCount > 3) { ... }
Thread.sleep(5000);
if (status.equals("ACTIVE")) { ... }

// GOOD: Named constants
private static final int MAX_RETRY_ATTEMPTS = 3;
private static final Duration RETRY_DELAY = Duration.ofSeconds(5);

public static final String STATUS_ACTIVE = "ACTIVE";
public static final String STATUS_INACTIVE = "INACTIVE";

if (retryCount > MAX_RETRY_ATTEMPTS) { ... }
Thread.sleep(RETRY_DELAY.toMillis());
if (STATUS_ACTIVE.equals(status)) { ... }  // null-safe!
```

## 15. Try-with-resources

Close resources automatically. Always use this for I/O.

```java
// BAD: Manual cleanup
public List<String> readLines(Path path) {
    BufferedReader reader = null;
    try {
        reader = Files.newBufferedReader(path);
        return reader.lines().toList();
    } finally {
        if (reader != null) {
            reader.close();  // May throw exception!
        }
    }
}

// GOOD: Try-with-resources
public List<String> readLines(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.lines().toList();
    }
}

// Multiple resources
public void copyData(Path source, Path target) throws IOException {
    try (InputStream in = Files.newInputStream(source);
         OutputStream out = Files.newOutputStream(target)) {
        in.transferTo(out);
    }
}
```
