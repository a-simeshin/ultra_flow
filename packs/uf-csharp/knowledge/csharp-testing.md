---
type: Reference
title: "C# tests and JUnit reports"
topic: csharp-testing
version: 1
tags: [csharp, csharp14, testing]
---
# C# tests and JUnit reports

Follow the suite's xUnit, NUnit or MSTest conventions. Check observable
results and persisted state. Inject time and identifiers when they affect
the outcome. Wait for a completion signal instead of delaying the test.

For VSTest, look for JunitXml.TestLogger in each test project. Propose a
package reference for review if it is missing. Keep reports separate by
assembly and target framework under TestResults so parallel runs do not
overwrite each other.

Check the runner before switching to Microsoft.Testing.Platform. Microsoft's
JUnit report extension uses `--report-junit`. Spekt's MTP logger uses
`--report-spekt-junit`. Confirm the installed extension and adapt the
project's test and check commands together.
