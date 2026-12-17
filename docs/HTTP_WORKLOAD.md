# Timed local HTTP and recovery verification

This is a repeatable synthetic experiment against a real local FastAPI process.
It is not a maximum-throughput test, a multi-user certification or a factory SLO.
There are no invented pass thresholds for latency. Results depend on the host,
workload, database size, cache warmth and test duration.

## Workload

Each worker uses a persistent HTTP client and cycles through health, a matched
question, a no-match question, full-history analytics, literal browsing, insertion,
duplicate rejection (409), invalid-input rejection (422) and missing-key rejection
(401). A 0.1-second pause follows every operation. This is a closed-loop workload:
slow responses reduce the arrival rate rather than building an unbounded queue.

The harness reuses vectors from the bundled synthetic records and changes IDs/model
labels only in a temporary database. It never regenerates the shipped corpus or
uses private data. Parent and backend socket audit hooks deny non-loopback requests;
clients ignore proxy environment variables. No external API or model is used.

Midway through the timed phase, a validated SQLite snapshot is taken while workers
continue. After the workload, the backend process is killed abruptly. A fresh
process must recover the exact row count and every acknowledged inserted ID.
The live snapshot is restored into a new path and served by another fresh process;
the snapshot count and a known incident must remain readable.

The report includes per-operation p50/p95/max latency, successful requests,
unexpected errors, retained writes, snapshot size in records, snapshot duration,
restart verification time and restore-plus-start time. The expected 401/409/422
responses are validated outcomes, not unexpected errors. Startup/restore timings
include local process startup and readiness checks. They are not downtime guarantees.

## Reproduce

Use the documented Python 3.12 setup and development requirements:

```bash
python -m scripts.verify_http_workload --seconds 300 --records 2500
```

Supported durations are 10–1800 seconds, record counts 500 or 2500, and workers 1–4.
Default: 60 seconds, 500 records, two workers. CI runs that smaller check and uploads
its own JSON report. Never substitute CI timings for another machine's results.

## Observed five-minute result

The local run started with 2,500 records and two workers, ran for 300.256 seconds,
validated 2,312 requests, and reported zero unexpected failures or external requests.
This count includes the correctly rejected 401/409/422 cases. All 256 acknowledged
inserts survived an abrupt backend kill and restart (2,756 records). The live snapshot
contained 2,624 records and restored with that exact count.

| Operation | p50 | p95 | Maximum |
|---|---:|---:|---:|
| Matched answer | 370.79 ms | 1,095.40 ms | 2,536.28 ms |
| No-match answer | 464.20 ms | 1,210.74 ms | 2,734.37 ms |
| Analytics | 149.13 ms | 485.57 ms | 1,470.89 ms |
| Literal browse | 94.17 ms | 239.49 ms | 795.86 ms |
| Insert | 8.47 ms | 33.83 ms | 277.03 ms |

Live snapshot/validation took 0.385 seconds, restart plus retained-ID verification
4.612 seconds, and restore plus startup/checks 3.418 seconds on this host.
These are observed timings, not promised recovery objectives. Repeated queries
benefit from the normal embedding cache after initial requests.

[Full local measurements](../tests/results/http-workload.json) include all operations,
platform and scope. The [smaller CI run](../tests/results/http-workload-ci.json) also passed: 60 seconds,
500 starting records, 1,079 validated requests, 120 writes retained after abrupt
restart, and a 560-record restored snapshot. Its timings remain separate from the
local result. See PROJECT_STATUS.md for the successful CI run and tested commit.

## Remaining limits

This does not simulate power loss, disk corruption, disk exhaustion, many days of
operation, high arrival-rate bursts, real factory text or concurrent browser users.
It does not prove Smart App Control compatibility or establish a deployment SLA.
Representative records, target hardware, an agreed latency budget and a supervised
pilot remain necessary before production approval.
