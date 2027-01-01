---
type: Reference
title: "Replaying a notebook from raw inputs"
topic: pydata-replay
version: 3
tags: [pydata, python, data, testing]
---
# Replaying a notebook from raw inputs

Chained assignment never works in pandas 3 (Context7: pandas copy-on-write
migration). The `ChainedAssignmentError` warning fails a test under
`filterwarnings = ["error"]` (the uf-python testing default), but a write through a subset held in its
own variable changes nothing and warns nothing. When a notebook feature
moves into a function, test it on a slice with a missing label and a
duplicate index and check the returned values, dtypes and the original
frame.

Strip outputs from the committed notebook (nbstripout as a git filter) to keep
diffs reviewable, and publish the executed copy, run in a fresh kernel, with
the input revision and environment lock. Reviewers lose inline plots in the
diff, so link the rendered result from the change.
