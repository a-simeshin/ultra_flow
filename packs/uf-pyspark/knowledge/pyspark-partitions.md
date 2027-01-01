---
type: Reference
title: "Testing a partition before a backfill"
topic: pyspark-partitions
version: 1
tags: [pyspark, python, data, testing]
---
# Testing a partition before a backfill

Keep reads and writes at the job boundary. Test the DataFrame transformation
in a local Spark session with explicit input schemas. For an order enrichment
job, include an unmatched order, two lookup rows for one customer and a null
key. A dropped row and a duplicated row can cancel out in the total count.

Compare the rows as a multiset and check the schema separately, including
nullability when consumers depend on it. Use exact comparisons for cents.
For a window that chooses the latest row, include equal timestamps and
require a stable tie breaker. Sorting the result in the test cannot repair
an ambiguous choice inside the window.

Local tests keep feedback fast but miss production skew and sink behavior.
Before expanding a backfill, write one representative partition to staging
with the production session settings. Compare counts per key and rejected
rows with the previous job, then repeat the write and verify that no keys
were duplicated. Keep full row collection confined to the tiny local case.

Checked 2027-01-01 against the Spark 4.0.1 guides to
[testing PySpark](https://spark.apache.org/docs/4.0.1/api/python/getting_started/testing_pyspark.html)
and [DataFrame equality](https://spark.apache.org/docs/4.0.1/api/python/reference/api/pyspark.testing.assertDataFrameEqual.html).
