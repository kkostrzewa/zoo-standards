---
name: onboard
description: Bring a new or existing (legacy) repository under Zoo team standards from zoo-standards. Use when asked to onboard a repo to zoo-standards, adopt Zoo standards, or set up standards sync.
---

# Onboard a repo to zoo-standards

You are bringing the repository in the current working directory under the
Zoo team's shared standards. Works for brand-new repos created from
zoo-template and for mature repos that predate the system. Never push or
merge: finish with a branch and a PR description for a human to review.

## 1. Get the standards

You need a clone of zoo-standards at the major version the team pins
(default `v1`), outside the repo being onboarded. If you were started from a
clone (the "any agent" bootstrap in its README), or one is already at the path
below from an earlier onboarding, reuse it, but only if it's clean and at the
current `v1`: a stale or locally edited clone would onboard the repo to
standards nobody released.

```bash
ZOO="${TMPDIR:-/tmp}/zoo-standards"   # or the clone you were started from
if [ -d "$ZOO/.git" ]; then
  git -C "$ZOO" fetch --quiet --depth 1 --force origin tag v1
  test -z "$(git -C "$ZOO" status --porcelain)" \
    && test "$(git -C "$ZOO" rev-parse HEAD)" = "$(git -C "$ZOO" rev-parse 'v1^{commit}')" \
    && echo "zoo-standards clone OK at v1" \
    || echo "zoo-standards clone is dirty or not at v1"
else
  gh repo clone kkostrzewa/zoo-standards "$ZOO" -- --depth 1 --branch v1 \
    || git clone --depth 1 --branch v1 https://github.com/kkostrzewa/zoo-standards "$ZOO"
fi
python3 -m pip install -r "$ZOO/sync/requirements.txt"
```

If the existing clone is dirty or not at `v1`, don't use it and don't clean
it up yourself (it may hold someone's work): tell the user, and clone fresh to
a new temporary directory instead, using that path as `ZOO` from here on.

Cloning prefers `gh`, which uses the user's GitHub login, so a private
zoo-standards works. If both clone commands fail with an authentication error,
stop and ask the user to run `gh auth login`. Don't ask for a token to paste
into the chat.

## 2. Survey the repo before changing anything

Report to the user, briefly:
- Detected stacks: `*.csproj`/`*.sln` means `dotnet`; `Cargo.toml` means `rust`.
- Which of these already exist: `.editorconfig`, `rustfmt.toml`/`.rustfmt.toml`,
  `clippy.toml`/`.clippy.toml`, `.globalconfig`, `Directory.Build.props`,
  `.github/PULL_REQUEST_TEMPLATE.md`, `README.md`, `.github/copilot-instructions.md`,
  `.github/instructions/*`, `.github/workflows/ci.yml`.
- Whether `.standards/zoo.yml` already exists. zoo-template ships that file, so
  check for `ONBOARDING.md` too:
  - `zoo.yml` and `ONBOARDING.md`: a new repo made from zoo-template, not
    onboarded yet. Set `stacks:` in `.standards/zoo.yml` (the script only detects
    stacks when that file is missing; if there's no code yet, ask the user which
    stack it will be), then continue with step 3.
  - `zoo.yml` only: already onboarded. Run `--mode sync` instead, do step 8, and stop.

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
ZOO="${TMPDIR:-/tmp}/zoo-standards"   # re-set (or your fresh clone's path): shell state may not persist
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
template as is. If `ONBOARDING.md` exists, delete it: its steps are done, and
leaving it would make the repo look new next time.

## 7. Commit and summarize

Commit with message `chore: onboard to zoo-standards`. Then give the user a PR
description covering: stacks, files seeded, files migrated to local
overrides, AI-instruction conflicts found, build warnings introduced, and a
reminder that CI on sync PRs waits for someone to approve the runs, unless the
repo has the `ZOO_APP_ID` variable and `ZOO_APP_PRIVATE_KEY` secret.

## 8. Let GitHub Actions open the sync PRs

`zoo-sync.yml` opens its PR with the default `GITHUB_TOKEN`, which GitHub
blocks unless the repo allows it. The setting is off by default, and while it's
off every sync that finds a change fails with "GitHub Actions is not permitted
to create or approve pull requests".

This is a repo setting, not a file, so it isn't part of the PR and takes effect
immediately. Never change it without asking. Skip this step if the repo already
has the `ZOO_APP_ID` variable (the GitHub App token doesn't need the setting) or
isn't on GitHub yet (say it's still to do).

Check which repo you're about to change, and its current value:

```bash
gh repo view --json nameWithOwner --jq .nameWithOwner
gh api 'repos/{owner}/{repo}/actions/permissions/workflow'
```

If `can_approve_pull_request_reviews` is already `true`, you're done. Otherwise
tell the user which repo it is, that the setting also lets workflows *approve*
PRs, and ask whether to turn it on. If they agree:

```bash
gh api -X PUT 'repos/{owner}/{repo}/actions/permissions/workflow' \
  -F can_approve_pull_request_reviews=true
```

Run the check again to confirm. It needs admin rights on the repo. If the user
declines, or either call is refused (not an admin, or an organization policy
forbids it), don't look for a workaround: list it in the PR description as a
required follow-up, with the command and the place in the UI (*Settings →
Actions → General → Workflow permissions*).
