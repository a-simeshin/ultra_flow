package example;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties("order")
public record Order(String number) {}
