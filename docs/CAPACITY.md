# Measured local workload

This is a bounded service-level experiment, not a production capacity guarantee.
Two temporary stores use replicas of the bundled synthetic records. Their IDs/model
labels differ for uniqueness; the original corpus and embedding identity are unchanged.
No real incident records are used. Socket connections and DNS are blocked.

Each run uses **4 workers and 24 operations**: 20 deterministic answers and 4 inserts.
Three queries are warmed first; answer operations include matches, wording assistance
and no-match cases. Every inserted record is checked after reopening the service.
The scalar reference and batched implementation run sequentially on the same host.
Timing varies with hardware, scheduling, cache state and other host activity.

| Records before writes | Scalar ops/sec | Batched ops/sec | Scalar answer p95 | Batched answer p95 |
|---|---:|---:|---:|---:|
| 500 | 5.87 | 10.57 | 1,596.49 ms | 708.07 ms |
| 2,500 | 1.40 | 2.36 | 5,269.62 ms | 4,334.39 ms |

Both runs had **zero operation errors**, and all four writes persisted at each
size. This includes short concurrent-write coverage, not a long soak test. The
batched engine retains cosine similarity, existing vectors and metadata filters;
rounding to 12 decimal places stabilizes numerical ranking ties. A scalar-oracle
regression checks ranking and scores, including zero vectors and empty filters.

Evidence: [scalar reference](../tests/results/capacity-scalar.json) and
[batched run](../tests/results/capacity.json). These are host-specific measurements,
not promised latency targets. Median answer latency at 2,500 records was 3,249.85 ms
for the scalar reference and 1,309.21 ms for the batched implementation.

Reproduce (run sequentially without other test workloads):

```bash
python -m scripts.verify_capacity --scalar-reference --output tests/results/capacity-scalar.json
python -m scripts.verify_capacity
```

The harness also accepts `--sizes 5000`, `--workers 1` through `8`, and
`--requests 6` through `200`. Larger sizes are **not claimed tested** here. CI runs
a smaller 500-record, 12-operation, two-worker regression in its own artifact;
those timings are not substituted for the recorded four-worker measurements.

## Limits

Search still scans matching records and parses their payloads before scoring. There
is no vector index, long-duration factory-load qualification or multi-user
service-level objective. A separate five-minute HTTP experiment is documented in
[HTTP_WORKLOAD.md](HTTP_WORKLOAD.md); it is not directly comparable to these shorter
service-level timings. SQLite dashboard totals and charts now aggregate
the complete matching database in a read transaction. Explorer searches and sorts
the full local history and shows 100 records per page, with exact counts and stable
ID tie-breaking. Root-cause tables display the top 20 groups and state their scope.
The optional Astra adapter retains its explicitly bounded 1,000-record snapshot.
Regression tests exercise 1,205 records, older records beyond the previous limit,
pagination, Unicode/literal search, filters, and a write during a summary snapshot.
These checks establish correctness, not a large-volume latency guarantee. Choose
realistic volume/latency targets and test actual records on the intended hardware
before wider deployment. The supported acceptance scope remains local single-user.
