---
type: Reference
title: Shell toolchain and CI
topic: shell-toolchain
version: 2
tags: [shell, bash5, powershell7, build, ci]
---
# Shell toolchain and CI

Gate every Bash change on ShellCheck. It catches the defects shell code
actually ships with (unquoted expansions, word splitting, ignored exit
codes), and the Google shell style guide requires it for scripts of any
size. Check formatting with shfmt in diff mode using the project's indent
settings, and test with Bats. A script that grows past about a hundred
lines or complex control flow is better rewritten in a structured language
than tested harder.

On Windows, CI must install Pester 5 explicitly: Windows ships Pester 3.4,
which cannot be updated in place and does not understand Pester 5 test
syntax. Pin
Pester and PSScriptAnalyzer versions, keep analyzer settings in a committed
file, and configure Pester's JUnit output through its configuration object.
Fail the build on analyzer errors and report warnings.

In a mixed project run both suites and keep both reports. Before trusting
a report, prove that a failing fixture produces a failed test.
