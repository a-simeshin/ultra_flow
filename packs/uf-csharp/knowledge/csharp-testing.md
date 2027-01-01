---
type: Reference
title: "C# tests and JUnit reports"
topic: csharp-testing
version: 2
tags: [csharp, csharp14, testing]
---
# C# tests and JUnit reports

Find out which test platform the repository runs before writing a test
command. With the .NET 10 SDK, `dotnet test` runs either in VSTest mode (the
default) or in Microsoft.Testing.Platform (MTP) mode, selected by the `test`
runner entry in `global.json`. The options differ between the modes, and
VSTest options are silently ignored by MTP projects, so a command copied from
the other mode can pass without producing the report. Keep a solution on one
platform; mixing them is unsupported.

For JUnit XML in VSTest mode, use the JunitXml.TestLogger package. In MTP mode
there are two extensions: Microsoft's JUnit report extension, which is still
experimental (pin its version before gating CI on its output), and the same
JunitXml.TestLogger package with its MTP switch. An option only exists when
the test project references the extension, so add the package to each test
project, not only to the command line.

Name report files per assembly and target framework (the `{asm}` and `{tfm}`
placeholders in MTP, the `{assembly}` and `{framework}` tokens in the logger).
Multi-project and multi-target runs otherwise write the same file name and
the last one overwrites the others.

Inject `TimeProvider` instead of reading `DateTime.UtcNow`, and drive time in
tests with `FakeTimeProvider`. Timers, `Task.Delay` and cancellation
timeouts that take a `TimeProvider` then advance with the fake clock, so a
timeout test runs in milliseconds and gives the same result every run.
