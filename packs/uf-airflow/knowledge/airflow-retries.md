---
type: Reference
title: "Shipping a DAG that survives retries"
topic: airflow-retries
version: 1
tags: [airflow, python, data, testing]
---
# Shipping a DAG that survives retries

Keep DAG construction cheap and deterministic. Build the graph from local
configuration and defer network reads to tasks. A scheduler parses files
repeatedly, so a slow catalog call at module scope can delay unrelated DAGs.
If a catalog defines the graph, ship a versioned snapshot with the DAG and
accept that topology changes need a new deployment.

Parse the DAG folder in the scheduler image with its actual providers.
Check the expected DAG IDs and upstream edges as well as import errors.
A clean import can still register zero DAGs. Keep these checks separate from
a task run so a broken provider can be diagnosed without warehouse access.

For a daily load, bind input and output to the same data interval. Stage
the result and replace that partition atomically where the sink supports it.
Retry after a simulated failure just after publication, then compare keys
and counts and confirm that the next interval stayed untouched. Staging
costs extra storage but prevents readers seeing half a backfill. Pass the
published location between tasks because retries can land on another worker.

Checked 2027-01-01 against [Airflow 3.1 best practices for DAG loading, testing and retries](https://airflow.apache.org/docs/apache-airflow/3.1.0/best-practices.html).
