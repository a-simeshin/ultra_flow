---
type: Reference
title: C ownership and headers
topic: c-conventions
version: 3
tags: [c, c17, code]
---
# C ownership and headers

Check every `count * size` that feeds an allocation for overflow. On C23
compilers (GCC 14 and later ship `stdckdint.h`) use `ckd_mul` and
`ckd_add`; on C17 wrap `__builtin_mul_overflow` in one helper so the switch
later is a one-line change.

For cleanup, choose between `goto` labels in reverse acquisition order and
the GCC and Clang `cleanup` attribute, which the Linux kernel adopted in
2023 (`cleanup.h`). The attribute removes the labels but is not portable to
MSVC and hides the release point from a reader; keep `goto` when the code
must build with MSVC.

With B11 on, a prototype comment cannot carry ownership. State it in the
function name or the parameter type (a `const` pointer borrows), and pass
the length with every buffer.
