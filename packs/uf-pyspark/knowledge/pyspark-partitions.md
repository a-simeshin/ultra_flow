---
type: Reference
title: "Testing a partition before a backfill"
topic: pyspark-partitions
version: 3
tags: [pyspark, python, data, testing]
---
# Testing a partition before a backfill

`assertDataFrameEqual` ignores row order by default, so it compares rows as
a multiset; totals alone do not, because a dropped row and a duplicated row
cancel out. Build the local input with an unmatched key, a duplicate lookup
key and a null key so both show up.

Spark's default `partitionOverwriteMode` is `static`, which for a
per-partition backfill can delete the whole table (Context7: spark
configuration). Set `dynamic` in the job's session, write one representative
partition to staging with the production session settings, then repeat the
write and check that no key was duplicated and other partitions are intact.
