---
name: zoo-onboard
description: Bring a new or existing (legacy) repository under Zoo team standards from zoo-standards. Use when asked to onboard a repo to zoo-standards, adopt Zoo standards, or set up standards sync.
---

# Onboard a repo to zoo-standards

You are bringing the repository in the current working directory under the
Zoo team's shared standards. Works for brand-new repos created from
zoo-template and for mature repos that predate the system. Never push or
merge: finish with a branch and a PR description for a human to review.

## 1. Get the standards

If you were started from a clone of zoo-standards (the "any agent" bootstrap
in its README), reuse that clone. Otherwise clone it, at the major version the
team pins (default `v1`), into a temporary directory outside the repo. Prefer
`gh`, which uses the user's GitHub login, so a private zoo-standards works:

```bash
ZOO="${TMPDIR:-/tmp}/zoo-standards"
gh repo clone kkostrzewa/zoo-standards "$ZOO" -- --depth 1 --branch v1 \
  || git clone --depth 1 --branch v1 https://github.com/kkostrzewa/zoo-standards "$ZOO"
python3 -m pip install -r "$ZOO/sync/requirements.txt"
```

If both fail with an authentication error, stop and ask the user to run
`gh auth login`. Don't ask for a token to paste into the chat.

## 2. Survey the repo before changing anything

Report to the user, briefly:
- Detected stacks: `*.csproj`/`*.sln` means `dotnet`; `Cargo.toml` means `rust`.
- Which of these already exist: `.editorconfig`, `rustfmt.toml`/`.rustfmt.toml`,
  `clippy.toml`/`.clippy.toml`, `.globalconfig`, `Directory.Build.props`,
  `.github/PULL_REQUEST_TEMPLATE.md`, `README.md`, `.github/copilot-instructions.md`,
  `.github/instructions/*`, `.github/workflows/ci.yml`.
- Whether `.standards/zoo.yml` already exists (if so, the repo is already
  onboarded: run `--mode sync` instead and stop).

If the stack detection looks wrong (e.g. a Rust repo with a stray sample
.csproj), write `.standards/zoo.yml` by hand first with the right `stacks:`.

## 3. Handle legacy files the script does not

The script migrates `.editorconfig` (existing content moves below the END
marker) and `rustfmt.toml`/`clippy.toml` (existing files become
`.standards/local/*` overrides). Handle these yourself:

- **Dotted names**: if the repo uses `.rustfmt.toml` or `.clippy.toml`, rename
  it to the undotted name first so the migration picks it up; rustfmt/clippy
  would otherwise read only one of the two.
- **Directory.Build.props exists**: don't replace it. Add
  `<Import Project="$(MSBuildThisFileDirectory)build/zoo.props" />` as the
  first child of `<Project>`, so the repo's own properties (after it) win.
- **.globalconfig exists**: leave it. It has `global_level` 100 by default and
  overrides `build/zoo.globalconfig` (level 0). If it sets `global_level`
  explicitly below 1, tell the user.
- **ci.yml exists**: don't overwrite it. Show the user the referenced-workflow
  version from `standards/consumer/ci-<stack>.yml` and ask whether to switch.
- **.github/copilot-instructions.md exists**: keep it. Read it next to
  `standards/ai/zoo-base.instructions.md` and list any rules that contradict
  each other: Copilot combines all instruction files, so contradictions must
  be resolved in text, not by precedence. If the repo needs to drop the base
  file entirely, add it to `exclude:` in `.standards/zoo.yml`.

## 4. Run the onboarding sync

```bash
ZOO="${TMPDIR:-/tmp}/zoo-standards"   # re-set: shell state may not persist between steps
git switch -c zoo/onboard
python3 "$ZOO/sync/zoo_sync.py" --repo . --mode onboard
python3 "$ZOO/sync/zoo_sync.py" --repo . --mode check
```

The check must report no drift.

## 5. Verify the build still passes

- dotnet: `dotnet build` - new analyzer warnings are expected on legacy code.
  Do not fix them wholesale. Suggest temporary severity overrides in the
  repo's own `.globalconfig` and list them in the PR body as follow-up work.
- rust: `cargo fmt --all --check` and `cargo clippy --all-targets`. If the
  standard format would rewrite many files, ask the user whether to include a
  separate "cargo fmt" commit or add overrides to `.standards/local/rustfmt.toml`.

## 6. Fill in seeded copy-once files

If `README.md` was seeded, replace the placeholder sections with what you
learned about the repo, keeping the "Standards" section. Leave the PR
template as is.

## 7. Commit and summarize

Commit with message `chore: onboard to zoo-standards`. Then give the user a PR
description covering: stacks, files seeded, files migrated to local
overrides, AI-instruction conflicts found, build warnings introduced, and a
reminder that the repo needs the `ZOO_APP_ID` variable and
`ZOO_APP_PRIVATE_KEY` secret if sync PRs should trigger CI.
