---
type: Reference
title: "Shipping a DAG that survives retries"
topic: airflow-retries
version: 3
tags: [airflow, python, data, testing]
---
# Shipping a DAG that survives retries

Run the DagBag test (Context7: airflow best practices, testing a Dag) in the
scheduler image with its real providers, separate from task runs, so a
broken provider shows up without warehouse access.

A retry repeats the whole task, including a write that already published.
Drill it: make the task fail just after publishing a staged partition, let it
retry, then compare keys and counts and check that the next interval is
untouched. Staging and atomic replace cost extra storage but keep readers
from seeing half a backfill.

If an external catalog defines the graph, ship a snapshot of it in a
versioned Dag bundle (for example `GitDagBundle`) instead of reading it at
parse time, so a rerun uses the topology it ran with; the cost is a
deployment for every topology change.
