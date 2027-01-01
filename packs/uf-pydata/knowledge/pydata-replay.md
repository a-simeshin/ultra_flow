---
type: Reference
title: "Replaying a notebook from raw inputs"
topic: pydata-replay
version: 1
tags: [pydata, python, data, testing]
---
# Replaying a notebook from raw inputs

Keep exploration in Jupyter. Once a cell defines a feature used by another
analysis, move it into a function with a DataFrame input and an explicit
output schema. In pandas 3 a change to a derived Series cannot update its
parent. Test a slice containing a missing label and a duplicate index, then
check the returned values, dtypes and the original frame. This catches a
silent no-op that a chart of aggregate counts can hide.

Before publishing, run the notebook in a fresh kernel on a versioned sample.
At the PyTorch boundary, check feature order, tensor shape and dtype with a
known row. Seed the sample run and compare floating results within a stated
tolerance on the target device. Bitwise replay across different devices is
an expensive and unreliable release criterion.

Keep the source notebook stripped and publish the executed copy with the
input revision and environment lock. Reviewers lose inline plots in the
diff, so link the rendered result from the change. Output verification alone
cannot catch a cell that depends on a variable left over from exploration.

Checked 2027-01-01 against [pandas 3.0 changes](https://pandas.pydata.org/pandas-docs/stable/whatsnew/v3.0.0.html),
[notebook execution](https://nbclient.readthedocs.io/en/latest/client.html)
and [PyTorch reproducibility](https://docs.pytorch.org/docs/2.9/notes/randomness.html).
