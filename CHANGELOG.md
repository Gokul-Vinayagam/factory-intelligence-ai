# Changelog

## HTTP workload and recovery evidence — unreleased

- Add a timed local HTTP workload with per-operation latency, expected error checks,
  backup during writes, abrupt backend termination and exact acknowledged-write
  recovery. Report the restored snapshot's actual count and startup timing.
- Add a smaller recurring CI run and an engineering case study for reviewers.
  This is synthetic qualification evidence, not a field-tested production rating.

## Full-history reporting — unreleased

- Replace SQLite's bounded dashboard snapshot with full matching-history aggregates
  from one read transaction; show exact source counts and top-20 cause scope.
- Search and sort all local records in Incident Explorer with 100-record pages,
  exact counts, stable ID tie-breaking and page reset after filters change.
- Preserve the legacy adapter's explicitly bounded display and existing vectors,
  records, import, backup and offline provider settings. No migration or dependency added.
- Add 1,205-record API/UI tests, Unicode/literal queries, pagination, empty results,
  sort validation and a summary concurrent-write consistency regression.

## Windows trust checks — 2026-12-17

- Record the user's Smart App Control block without treating functional tests as
  proof of Windows trust. Document free options and signing eligibility limitations.
- Audit the exact existing release and future builds with Windows Authenticode,
  including embedded native libraries. Hold automatic publication if any signature
  is missing/invalid; leave local data and security policies untouched.

## Windows preview — 2026-12-17

- Package the existing app into one Windows x64 executable with a bundled Python
  runtime, loopback services, offline hash mode and persistent user-folder storage.
- Add disposable self-test and verified backup commands, plus real packaged browser
  acceptance and restart checks before publishing a downloadable release.
- Close SQLite connections immediately after transactions and reads. Windows
  verification exposed file handles retained until garbage collection; regression
  tests cover successful operations and rejected writes/model changes.

## 0.4.0 — 2026-12-16

- Add preview-first local CSV/JSON import in the dashboard, CLI and API, with
  explicit source labels, file/batch limits, duplicate checks and atomic commits.
- Preserve optional write-key protection for import commits and reject external
  provider configuration for bulk import.
- Batch SQLite cosine calculations with NumPy without changing stored vectors or
  embedding identity; stabilize floating-point ties and check a scalar oracle.
- Add short concurrent read/write workload measurements and restart checks at
  500 and 2,500 synthetic records. Publish actual timings and scalability limits.
- Extend browser and Docker acceptance to import, backup and restore imported data.
- Add import/rollback/race/provenance/CLI tests; include ingestion in core coverage.

## 0.3.0 — 2026-12-16

- Refresh the six-page interface with a light workspace, clearer hierarchy,
  accessible focus styling, overview shortcuts and readable source-record details.
- Add cited text evidence downloads, stale-result notices, helpful empty/error
  states, clearer field guidance and local backup instructions.
- Render incident descriptions/actions as plain text and neutralize common
  spreadsheet-formula prefixes in CSV exports.
- Add consistent SQLite snapshots, structural/record/vector validation and recovery
  to a new path; never overwrite an existing database or backup.
- Add recovery/workflow tests, restored-database process acceptance, mobile overflow
  checks and container backup verification. No new dependencies or cloud services.
- Document real-data, capacity, security and target-platform production gates.

## 0.2.0 — 2026-12-16

- Add disclosed, optional local wording assistance for common typos and maintenance
  abbreviations while retaining the existing embedding identity and similarity gate.
- Add direct incident-ID lookup with hard filters and an explicit lookup match type.
- Reject hash matches supported only by a machine name.
- Group retrieved evidence by machine and cause, show source counts and observed
  per-group downtime ranges, and warn against combining conflicting repair records.
- Explain matching terms in the copilot and preserve existing answer API fields.
- Add 12 offline regression/API/UI tests, a 16-case before/after development report,
  and browser acceptance for assisted search and ID lookup after restart.
- No new runtime dependencies, database migration, paid service or model download.

## 0.1.0 — 2026-12-14

Initial portfolio publication of the existing standalone application. This entry
records the assembled release; it does not invent dates for recovered milestones.

### Included

- Six local Streamlit dashboard pages backed by FastAPI and persistent SQLite.
- Zero-download hash embeddings, cached vectors, filters and similarity search.
- Deterministic evidence answers, incident citations, historical actions, observed
  downtime ranges and an explicit no-close-match fallback.
- Optional MiniLM loading from verified local weights with runtime downloads disabled.
- Default offline mode rejecting external providers; optional legacy adapters retained.
- Synthetic incident dataset, evaluation questions, screenshots and a recorded demo.
- Non-root Docker configuration, local persistent volume and internal Compose network.
- Automated tests, offline browser acceptance, coverage and GitHub Actions configuration.
- Reproducible installation instructions, contribution guide and MIT license.

### Publication fixes

- Pin CI to Ubuntu 24.04 for the bundled Playwright version.
- Publish local Docker ports through a fixed-destination gateway while keeping
  backend and dashboard isolated on their internal network.
- Add container browser/API acceptance and persistent-volume checks across backend
  restart and recreation; clear prior reports before each CI run.

### Verification boundaries

See [PROJECT_STATUS.md](PROJECT_STATUS.md) for executed checks and current publication
status. Real MiniLM inference and Docker execution require suitable local artifacts
or tooling; neither is implied by the presence of configuration or mocked tests.
