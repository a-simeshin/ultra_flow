---
type: Reference
title: Shell script conventions
topic: shell-conventions
version: 1
tags: [shell, bash5, powershell7, code]
---
# Shell script conventions

Declare the interpreter and keep arguments separate from command text. In
Bash, quote expansions and build argument lists with arrays so spaces and
wildcards survive. Check the exit status where a failure changes the next
step. Keep cleanup safe when only part of the work completed.

In PowerShell, return objects on the success stream and reserve diagnostic
streams for messages. Check native command exit codes before continuing.
Keep formatting at the display boundary so callers can still use the objects.

Preserve shebangs, ShellCheck directives and PowerShell requirements during
comment cleanup. Use the Bash grammar only for Bash. PowerShell shares the
line comment marker and also has block comments beginning with `<#`.
