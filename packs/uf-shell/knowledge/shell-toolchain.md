---
type: Reference
title: Shell toolchain and CI
topic: shell-toolchain
version: 1
tags: [shell, bash5, powershell7, build, ci]
---
# Shell toolchain and CI

Use the project's pinned tools and look up APIs in Context7 at the resolved
versions. For Bash 5 or later, use shfmt for formatting and ShellCheck for
lint. Run Bats from the project root and collect `report.xml`. For PowerShell
7.5 or later, use PSScriptAnalyzer for formatting and lint. Collect Pester's
JUnit report from `junit.xml`.

The default checks run Bats. Windows selects Pester. On a different host,
select the commands for the project's language in the project configuration.
For a mixed project, run both suites in CI and keep both reports. Limit
formatting to files for the selected interpreter.

If a tool is missing, propose the team's equivalent or an approved install.
Verify that the failing fixture produces a failed test and the passing
fixture produces a successful one before trusting the reports.
