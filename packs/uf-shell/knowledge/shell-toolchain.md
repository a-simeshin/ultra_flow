---
type: Reference
title: Shell toolchain and CI
topic: shell-toolchain
version: 4
tags: [shell, bash5, powershell7, build, ci, code]
---
# Shell toolchain and CI

Gate Bash on ShellCheck, check formatting with shfmt in diff mode using the
project's settings, and test with Bats. Past about a hundred lines, rewrite the
script in a structured language rather than test it harder (Context7:
google shell style guide).

On Windows CI, Pester 5 installs beside the built-in 3.4 (Context7: pester
installation). Pin Pester and PSScriptAnalyzer, commit the analyzer
settings file, and fail on analyzer errors.

In a mixed project run both suites and keep both JUnit reports. Before
trusting a report, prove that a failing fixture produces a failed test.

B11 comment cleanup keeps shebangs, ShellCheck directives and `#Requires`.
PowerShell shares the `#` line comment and also has `<# ... #>` blocks; use
the Bash grammar only for Bash.
