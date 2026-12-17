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

For the local five-minute run, read
[http-workload.json](../tests/results/http-workload.json) once verification is complete.
PROJECT_STATUS.md distinguishes executed results from pending checks.

## Remaining limits

This does not simulate power loss, disk corruption, disk exhaustion, many days of
operation, high arrival-rate bursts, real factory text or concurrent browser users.
It does not prove Smart App Control compatibility or establish a deployment SLA.
Representative records, target hardware, an agreed latency budget and a supervised
pilot remain necessary before production approval.
