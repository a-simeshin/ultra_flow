---
type: Reference
title: "C# tests and JUnit reports"
topic: csharp-testing
version: 4
tags: [csharp, csharp14, testing]
---
# C# tests and JUnit reports

uf's test and check commands pass
`--logger junit;LogFilePath=TestResults/{assembly}-{framework}.xml`, which
needs the JunitXml.TestLogger package in every test project and works only
when `dotnet test` runs in VSTest mode. Check the `test.runner` entry in
`global.json` before trusting the report:

- In Microsoft.Testing.Platform (MTP) mode the command fails with exit code
  5; in VSTest mode, arguments meant for MTP are dropped silently (Context7:
  dotnet test with MTP).
- The runner can differ between machines: `global.json` is found by
  searching up from the working directory, its keys are case sensitive,
  SDKs before 10 ignore it, and from .NET 11 `DOTNET_TEST_RUNNER` overrides
  it. A CI job can fall back to VSTest while a laptop runs MTP, pass, and
  publish no report.

Either keep the solution in VSTest mode with the logger package, or switch it
to MTP and override the check commands with the JUnit report extension
(`--report-junit`, still experimental: pin its version). In MTP, add
`--minimum-expected-tests` so a silent fallback fails. Keep `{assembly}` and
`{framework}` in the file name; otherwise multi-project and multi-target runs
overwrite one report.

Vulnerabilities go through uf's separate audit command, so keep NuGet audit
warnings out of `TreatWarningsAsErrors` (Context7: NuGet auditing packages).
