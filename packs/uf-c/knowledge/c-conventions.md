---
type: Reference
title: C ownership and headers
topic: c-conventions
version: 1
tags: [c, c17, code]
---
# C ownership and headers

Give each allocation one owner. Document whether a function borrows a
buffer or takes ownership, and pass the buffer length alongside the pointer.
Check size calculations before allocating. Exercise every cleanup path after
a partial initialization failure.

Make each header self-contained. Include the matching header first in its
implementation file so missing dependencies surface at compile time.
B11 has no comment directives here. Both `#pragma` and `#include` are
preprocessor directives.
