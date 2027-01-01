---
type: Reference
title: "Rust workspace conventions"
topic: rust-conventions
version: 2
tags: [rust, rust185, code, build]
---
# Rust workspace conventions

B11 keeps `// SAFETY:` comments before `unsafe` blocks. If the crate enables
`#![deny(missing_docs)]` or `clippy::missing_docs_in_private_items`, report
the conflict with B11 to the owner and keep the existing lint policy.

cargo-deny's `advisories` check reads the same RustSec database as
cargo-audit, so a project that runs `cargo deny check` needs no separate
`cargo audit` step. Propose deny.toml changes for team review.
