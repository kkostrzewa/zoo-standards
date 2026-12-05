# {{REPO_NAME}}

> Seeded once by zoo-standards onboarding. This repo owns this file now.

## Standards

This repo receives shared standards from
[zoo-standards](https://github.com/kkostrzewa/zoo-standards). A scheduled
workflow (`.github/workflows/zoo-sync.yml`) opens a PR when they change.

| You may edit | Managed (don't edit; override instead) |
| --- | --- |
| `.editorconfig` **below** the END marker | `.editorconfig` above the END marker |
| `.standards/local/*` | `rustfmt.toml`, `clippy.toml` (generated) |
| `.globalconfig`, `Directory.Build.props` | `build/zoo.globalconfig`, `build/zoo.props` |
| `.github/instructions/<repo>.instructions.md` | `.github/instructions/zoo-*.instructions.md` |

To opt out of a managed file entirely, list it under `exclude:` in
`.standards/zoo.yml`.
