---
type: Reference
title: "C# project conventions"
topic: csharp-conventions
version: 1
tags: [csharp, csharp14, code, build]
---
# C# project conventions

Check global.json for the SDK policy and the project file for target
frameworks, nullable settings and language overrides. Read Directory.Build.props
and Directory.Packages.props for inherited settings. Look up library APIs
in Context7 at the versions resolved in packages.lock.json or project.assets.json.

Keep nullable warnings visible. Validate external input at the boundary and
propagate cancellation through asynchronous work. Dispose resources in the
scope that owns them.

Follow .editorconfig when formatting. Run dotnet format on changed files and
review Roslyn diagnostics from the build. Investigate transitive advisories
alongside direct dependencies before proposing package upgrades.

Detection uses exact filenames. Shared .NET build files can also belong to
other languages. Confirm the project contains C# and set an explicit path
mapping for libraries whose only marker is a custom-named .csproj.
