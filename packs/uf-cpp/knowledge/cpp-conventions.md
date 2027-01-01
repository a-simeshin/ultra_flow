---
type: Reference
title: C++ ownership and headers
topic: cpp-conventions
version: 1
tags: [cpp, cpp20, code]
---
# C++ ownership and headers

Tie resource lifetimes to objects and prefer values for ownership. Use a
non-owning view only when its backing object outlives every use. Check
iterator and reference validity after changing a container. Keep exception
handling at a boundary that can recover or report the failure.

Make each header self-contained. Include the matching header first in its
implementation file so missing dependencies surface at compile time.
B11 has no comment directives here. Both `#pragma` and `#include` are
preprocessor directives.
