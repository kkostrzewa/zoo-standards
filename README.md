# zoo-standards

Part of the demo for **[Feeding the Zoo: Keeping AI Instructions and Shared Standards Fresh Across GitHub Repos](https://dot-star.blogspot.com/)** on dot-star.
<!-- TODO: point the link at the post itself once it's published -->

Shared standards for the Zoo team's repositories, and the machinery that keeps
them fresh.

| Repo | Role |
| --- | --- |
| [zoo-template](https://github.com/kkostrzewa/zoo-template) | Where new repos start |
| [zoo-standards](https://github.com/kkostrzewa/zoo-standards) | Shared standards, sync action, onboarding skill |
| [zoo-dotnet-app](https://github.com/kkostrzewa/zoo-dotnet-app) | .NET consumer |
| [zoo-rust-app](https://github.com/kkostrzewa/zoo-rust-app) | Rust consumer |

- **Starting a thing:** new repos are created from
  [zoo-template](https://github.com/kkostrzewa/zoo-template).
- **Maintaining a thing:** this repo. Each consumer runs a scheduled workflow that
  pulls `kkostrzewa/zoo-standards@v1` and opens a PR when anything changed.
- **Bringing in a legacy thing:** the [`onboard`](skills/onboard/SKILL.md)
  agent skill (`/zoo:onboard` in Claude Code).

## Onboarding a repo

The onboarding skill never lives in the repo being onboarded. It's a tool on
your machine (or your agent's), fetched from here. That's what makes it work
for legacy repos that have never heard of zoo-standards. Pick one way:

**Any AI coding agent (Claude Code, Copilot CLI, Codex, Gemini CLI, …).**
From the repo you want to onboard, paste:

> Clone zoo-standards with
> `gh repo clone kkostrzewa/zoo-standards "${TMPDIR:-/tmp}/zoo-standards" -- --depth 1 --branch v1`,
> then read `skills/onboard/SKILL.md` in that clone and follow it for this repo.

It works for a private zoo-standards too: the agent's shell uses your `gh` (or
git) credentials, so anyone who can read this repo can onboard. The clone isn't
wasted, either: the skill runs the sync script from it.

**Claude Code plugin (install once per machine).**

```
/plugin marketplace add kkostrzewa/zoo-standards
/plugin install zoo@zoo
```

Then, in any repo, run `/zoo:onboard` or just ask: *"onboard this repo to
zoo-standards."* For a private zoo-standards, Claude Code fetches the
marketplace with your git credentials.

**By hand.** Clone as above, run
`python3 <clone>/sync/zoo_sync.py --repo . --mode onboard`, and use steps 2–5
and 8 of [SKILL.md](skills/onboard/SKILL.md) as a checklist.

## How standards are distributed

Each file in [`manifest.yml`](manifest.yml) has a strategy:

| Category | Strategy | What happens on sync | Examples |
| --- | --- | --- | --- |
| Copy once | `copy-once` | Seeded by onboarding only if missing; repo-owned after that | PR template, README, `Directory.Build.props`, consumer workflows |
| Concatenation | `concat` | Managed block rewritten above the END marker; everything below kept | `.editorconfig` |
| Structured merge | `toml-merge` | `standards/…` deep-merged with `.standards/local/…`, local wins | `rustfmt.toml`, `clippy.toml` |
| Referenced | (none) | Not copied; consumers `uses:` it at `@v1` | `.github/workflows/*-ci.yml` |
| Native layering | `managed` | Overwritten; the tool layers it under repo files | `build/zoo.globalconfig`, `build/zoo.props` |
| AI layering | `managed` | Overwritten; Copilot combines it with repo instruction files | `.github/instructions/zoo-*.instructions.md` |

Why structured merge: TOML forbids duplicate keys, so concatenation would
produce an invalid file. And rustfmt and clippy use the first config they
find without merging. So the sync does the merge and writes the result.

## Consumer layout

```
.standards/
  zoo.yml              # stacks + exclude list (repo-owned)
  zoo.lock.json        # what was synced, with hashes (written by sync)
  local/               # structured-merge overrides (repo-owned)
.editorconfig          # managed top, local bottom
rustfmt.toml           # generated: base + .standards/local/rustfmt.toml
build/zoo.props        # managed; imported first by Directory.Build.props
build/zoo.globalconfig # managed; global_level 0, loses to repo .globalconfig (100)
.github/instructions/zoo-*.instructions.md   # managed
.github/instructions/<repo>.instructions.md  # repo-owned additions
```

## Drift check

`zoo-drift.yml` runs the action with `mode: check` on every PR. It compares
against `.standards/zoo.lock.json`, not against the latest standards, so:

- hand-editing a managed file, or the managed part of `.editorconfig`, fails the PR;
- editing `.standards/local/*` without re-running the sync fails the PR;
- a new standards release that hasn't been synced yet does **not** fail unrelated PRs.

Run the sync locally:

```bash
git clone --depth 1 --branch v1 https://github.com/kkostrzewa/zoo-standards ../zoo-standards
pip install -r ../zoo-standards/sync/requirements.txt
python3 ../zoo-standards/sync/zoo_sync.py --repo . --mode sync
```

## GitHub settings

Repo settings live in GitHub, not in files, so the sync can't deliver them.
[`settings.yml`](settings.yml) lists the settings and the repos that get them,
and someone with admin rights applies it from a clone of this repo:

```bash
pip install -r sync/requirements.txt
python3 tools/repo_settings.py           # show differences, change nothing
python3 tools/repo_settings.py --apply   # make the changes
```

Merging a change to `settings.yml` doesn't apply it; run the script afterwards.
A repo that isn't listed is left alone, and removing one doesn't undo what was
applied.

The drift check only reports: GitHub still allows the merge when it fails.
`required_checks` makes it block, by adding a ruleset named "zoo-standards
required checks" to each listed repo. Other rulesets are left alone. Two effects:

- Nothing can be pushed straight to the default branch; changes need a PR.
- A sync PR can't be merged until its held CI runs are approved.

"Actions may open PRs" isn't here because the sync needs it to work at all:
onboarding handles it (see [Tokens](#tokens)).

## Tokens

- **Reading standards:** no token needed. The standards ship inside the action, so
  `uses: kkostrzewa/zoo-standards@v1` fetches them. If this repo were private,
  it would need *Settings → Actions → Access* set to allow other repos in the
  account or org. The same setting covers the reusable CI workflows.
- **Opening the sync PR:** the default `GITHUB_TOKEN` works only if the repo
  allows it: turn on *Settings → Actions → General → Workflow permissions →
  Allow GitHub Actions to create and approve pull requests*. It's off by default,
  and the onboarding skill offers to turn it on. Even then, CI on the PRs it opens
  waits until someone with write access approves the runs on the PR. To avoid
  both, set a GitHub App's ID in the `ZOO_APP_ID` variable and its key in the
  `ZOO_APP_PRIVATE_KEY` secret, and `zoo-sync.yml` will use
  `actions/create-github-app-token` instead.

## Make it yours

Take the plumbing, bring your own water. You need two repos: zoo-standards and
zoo-template (the apps are demos). Clone fresh (not a fork), then:

```bash
python3 zoo-standards/tools/rebrand.py --dry-run --owner acme --prefix ostrich zoo-standards zoo-template
python3 zoo-standards/tools/rebrand.py           --owner acme --prefix ostrich zoo-standards zoo-template
```

It renames owner, prefix, files, folders and markers; re-syncs the template;
resets `standards/VERSION` to `1.0.0`; runs the tests; and fails if any `zoo` is
left. Then:

1. Replace the contents of `standards/` with your team's actual standards.
   Start empty and add back only what you agree on: the demo rules are placeholders.
2. Edit `settings.yml`: it still lists the demo apps, which your set doesn't have.
3. Create both repos under your owner and push.
4. Publish release `v1.0.0` of `<prefix>-standards`. Consumers pin `@v1`, so
   nothing works until that release exists. The tag must match `standards/VERSION`,
   or the `release` workflow fails and `v1` is never created.

## Releasing

1. Change standards and update `standards/VERSION` (e.g. `1.1.0`).
2. Publish release `v1.1.0`. The `release` workflow moves the `v1` tag.
3. Consumers pick it up at their next scheduled sync. Breaking changes go to `v2`.
