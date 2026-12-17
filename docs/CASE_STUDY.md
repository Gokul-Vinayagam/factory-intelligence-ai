# Engineering case study

Factory Intelligence AI explores a practical maintenance problem: useful incident
history exists, but a technician needs a fast way to find related observations and
understand which records support an answer. The application retrieves history,
shows cited causes/actions and declines when it cannot find a close match.
The supplied records are synthetic. No industrial effectiveness is claimed.

## Design choices and tradeoffs

| Choice | Benefit | Deliberate limit |
|---|---|---|
| SQLite and local services | Persistent data without accounts, cloud databases or runtime connectivity | Supported scope is one local user; no shared-service qualification |
| Hash embeddings by default | Reproducible zero-download search | Word similarity is weaker than validated semantic retrieval |
| Deterministic evidence generation | Causes, fixes and downtime come from cited retrieved records | Historical patterns are not diagnoses or predicted repair times |
| Full-history SQL aggregates | Correct dashboard totals beyond the old 1,000-record view | Search still scans vectors; no large-scale performance promise |
| Preview-first import and validated backups | Review provenance and reject partial/duplicate imports; restore without overwriting live data | Operators still need an actual backup schedule and protected copy |
| Explicit publication checks | Unsigned Windows builds are held despite passing functional tests | Smart App Control compatibility remains unresolved |

## Problems discovered and corrected

Windows packaging exposed SQLite connections that depended on garbage collection
to release file handles. Explicit connection closure fixed temporary-store cleanup,
and regression tests cover successful operations and rejected writes/model changes.

Dashboard totals and explorer searches originally stopped at 1,000 rows. SQLite
reporting now uses complete-history aggregates within one read transaction. Explorer
searches/sorts before pagination, with stable ID tie-breaking and exact counts.
Tests cover 1,205 records and a concurrent write during a summary.

The actual Windows executable passed browser and restart checks, but the owner's
Smart App Control blocked it. An Authenticode audit found 247 unsigned native files
among 326 checked. The project records this as a release blocker rather than calling
the functional CI result proof of Windows trust.

## How to review the evidence

Start with [PROJECT_STATUS.md](../PROJECT_STATUS.md) for observed test counts, coverage,
source commits and CI links. Review [full-history evidence](../tests/results/full-history-verification.json),
[Windows signature evidence](../tests/results/windows-trust-preview2.json),
and [HTTP workload methodology](HTTP_WORKLOAD.md). The tests use disposable stores;
the bundled dataset, user records and embedding identities remain intact.

A five-minute local HTTP check on 2,500 synthetic records validated 2,312 requests
with zero unexpected failures. It checked rejected inputs, a backup during writes,
256 acknowledged inserts after abrupt restart, and a separate restored snapshot.
Matched-answer p95 was 1,095.40 ms on that host. This is a paced, closed-loop workload;
it does not establish maximum throughput or field effectiveness.

The next acceptance evidence must come from target Windows machines and authorized,
technician-reviewed incident data. [Production readiness gates](PRODUCTION_READINESS.md)
separate implemented engineering checks from those unverified field requirements.
