---
type: Reference
title: "C# project conventions"
topic: csharp-conventions
version: 2
tags: [csharp, csharp14, code, build]
---
# C# project conventions

Read `Directory.Build.props` and `Directory.Packages.props` before changing a
project file. They set properties and package versions for every project
below them, so a setting added to one `.csproj` may be overridden or may
contradict the rest of the repository.

Keep `<Nullable>enable</Nullable>` and make nullability warnings errors with
`<WarningsAsErrors>nullable</WarningsAsErrors>`. A nullable warning left as a
warning becomes noise that nobody reads, and the annotations stop matching the
code. In a legacy project that cannot build clean, migrate file by file with
`#nullable enable` rather than switching the warnings off; the end state has
no `#nullable` directives. Do not silence a warning with `!` or `null!`
unless the value is provably set.

Put a `CancellationToken` as the last parameter of every public async method
that does I/O, and forward it to every call that accepts one (analyzer CA2016
flags the calls that drop it). Without it a cancelled request keeps running
its database query or HTTP call to the end.

Manage package versions centrally in `Directory.Packages.props` so every
project resolves the same version. NuGet audit runs on restore and, for
projects targeting .NET 10 or later, reports transitive vulnerabilities too.
Fix a transitive advisory by updating the closest direct package first, and
pin the transitive package only if that fails; pinning in a library turns it
into a dependency of the published package. Make audit warnings errors in a
dedicated CI job rather than in every build, so a newly published advisory
does not block unrelated fixes.
