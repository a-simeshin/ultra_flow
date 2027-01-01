---
type: Reference
title: "Tokio service boundaries"
topic: tokio-kit
version: 1
tags: [rust, tokio, tokio1, code]
---
# Tokio service boundaries

Check Cargo.toml for enabled features and Cargo.lock for resolved versions.
Use Context7 at those versions for crate APIs. Follow the project's existing
choices when dividing responsibilities.

- Let tokio own task execution and shutdown. Keep axum handlers thin and
  apply shared request policies through tower middleware.
- Use serde at serialization boundaries. Keep sqlx transactions inside the
  persistence layer and avoid holding them open during reqwest calls.
- Use thiserror for errors callers need to distinguish and anyhow for
  application context. Record structured diagnostics with tracing and
  exclude secrets from fields.
- Parse command-line options with clap at startup and pass validated
  settings to the service.
