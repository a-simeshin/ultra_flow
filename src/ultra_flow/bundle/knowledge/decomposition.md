---
tags: [decomposition]
topic: decomposition
version: "1"
---
# Split a change

Split L and larger changes into children of class M or smaller. B1 also
requires a split whenever the whole change exceeds 200 production lines
by default. Class rules cannot raise that limit.

1. Agree on the public contract first. Record compatibility tests and which
   teams depend on the contract before scheduling consumers.
2. Isolate each migration in its own change with verification and a rollback
   plan. Order dependent work so existing consumers keep working.
3. Cut vertical slices. Each child delivers one observable behavior with
   its implementation and tests. For example, ship one working export format
   before adding another.
4. List the children and their dependencies under `## Sub-changes` in the
   parent proposal. Groom, review and approve each child separately. Build
   the children in dependency order and check B1 for each one.
