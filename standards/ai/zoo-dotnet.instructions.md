---
applyTo: "**/*.cs,**/*.csproj,**/*.props"
---
<!-- MANAGED BY zoo-standards - DO NOT EDIT. Overwritten on every sync. -->

# Zoo team .NET standards

- Nullable reference types are on. Flag `!` (null-forgiving) without a comment justifying it.
- Prefer `async`/`await` end to end; flag `.Result` and `.Wait()`.
- Use file-scoped namespaces and `ILogger<T>` with structured message templates.
- Analyzer severities come from `build/zoo.globalconfig`; don't suggest `#pragma`
  suppressions without a reason.
