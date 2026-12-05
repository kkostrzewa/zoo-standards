---
applyTo: "**"
---
<!-- MANAGED BY zoo-standards - DO NOT EDIT. Overwritten on every sync.
     Add repo-specific guidance in .github/instructions/<repo>.instructions.md.
     Copilot combines all matching instruction files; nothing here can be
     "overridden" except by excluding this file in .standards/zoo.yml. -->

# Zoo team review and coding standards

When reviewing or writing code in this repository:

- Prefer small, focused changes. Flag PRs that mix refactoring with behavior changes.
- Every behavior change needs a test. Point out untested branches.
- Do not suggest edits to files marked "MANAGED BY zoo-standards". If a managed
  rule seems wrong for this repo, suggest a local override instead (see README).
- Public APIs need doc comments explaining *why*, not restating *what*.
- Treat secrets, tokens, and connection strings in code as blocking issues.
- If repo-specific instructions conflict with these, follow the repo-specific
  ones and mention the conflict in your review.
