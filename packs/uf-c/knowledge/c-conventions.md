---
type: Reference
title: C ownership and headers
topic: c-conventions
version: 2
tags: [c, c17, code]
---
# C ownership and headers

Check every size computation that feeds an allocation for overflow, because
a wrapped `count * size` allocates a short buffer and the later writes
corrupt the heap. On C23 use `ckd_mul` and `ckd_add` from `stdckdint.h`; on
C17 use the GCC and Clang `__builtin_mul_overflow` family behind a small
helper. The cost is one branch per allocation, which is cheap next to the
bug it prevents.

Release resources through one cleanup block per function, reached by `goto`
labels in reverse order of acquisition. The Linux kernel style uses it
because every error path then runs the same release code, and a later edit
cannot forget one exit. Nested `if` ladders are acceptable for two
resources; past that they hide leaks. Run the failure paths under
AddressSanitizer, since a partial initialization leak rarely shows up in a
passing test without it.

Make each header self-contained and include it first in its own `.c` file,
so a missing include breaks the build of that file and not of a distant
caller. State in the prototype comment whether a function borrows or takes
ownership of a pointer, and pass the length with every buffer.
