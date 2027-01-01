---
type: Reference
title: Shell tests and isolation
topic: shell-testing
version: 1
tags: [shell, bash5, powershell7, testing]
---
# Shell tests and isolation

Put Bats cases in `tests/*.bats` and Pester cases in `tests/*.Tests.ps1`.
Resolve fixture paths relative to the test file. Give each case a temporary
directory and restore changed environment variables even after failure.

Exercise empty inputs, spaces, wildcard characters and failing child
processes. Assert exit status and output separately. For PowerShell, check
the objects that reach the caller. A message printed to the host can look
correct while the pipeline receives nothing.

Wait for an observable result with a deadline. Fixed sleeps make tests
depend on machine load. Mock external effects sparingly and verify the
resulting state before relying on call counts.
