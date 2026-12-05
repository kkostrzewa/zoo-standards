---
applyTo: "**/*.rs,**/Cargo.toml"
---
<!-- MANAGED BY zoo-standards - DO NOT EDIT. Overwritten on every sync. -->

# Zoo team Rust standards

- No `unwrap()`/`expect()` outside tests and `main` without a comment proving it can't fail.
- Library errors use `thiserror`; application errors may use `anyhow`.
- Flag `unsafe` blocks without a `// SAFETY:` comment.
- Formatting and lint thresholds come from the generated `rustfmt.toml` /
  `clippy.toml`; suggest changes to `.standards/local/*` instead of those files.
