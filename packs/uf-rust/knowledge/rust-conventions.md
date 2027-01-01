---
type: Reference
title: "Rust workspace conventions"
topic: rust-conventions
version: 1
tags: [rust, rust185, code, build]
---
# Rust workspace conventions

Follow the crate's edition and minimum supported Rust version. Check the
workspace manifest for inherited dependencies and use Cargo.lock to identify
the resolved versions before asking Context7 for library APIs.

Keep unsafe operations in small blocks. Place a `// SAFETY:` explanation
immediately before each block and state which invariant makes it safe.
B11 permits this directive. If the crate enables `#![deny(missing_docs)]` or
`clippy::missing_docs_in_private_items`, report the conflict to the owner
and preserve the existing lint policy.

Run `cargo fmt` and review the diff before committing. Use Clippy across all
workspace targets. When dependencies change, review Cargo.lock, run
`cargo audit` for advisories and check bans, licenses and sources with
`cargo deny`. Propose changes to deny.toml for team review.
