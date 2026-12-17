# Factory Intelligence AI — verification and publication status

Updated: 17 December 2026 (Asia/Kolkata).

## Permanent architecture

SQLite is the primary persistent database. Normal local operation requires no
internet, external authentication, API keys, cloud database or external LLM.
All six Streamlit pages use local FastAPI, hash embeddings and deterministic
answers from retrieved evidence. MiniLM and cloud adapters remain optional;
cloud adapters are rejected by the default offline mode.

## HTTP workload and recovery — current verification

- **135 tests passed; 721/755 core statements = 95.50% coverage**. The two new
  harness regressions reject unexpected HTTP statuses and verify tail-percentile
  reporting. Production application behavior/dependencies were unchanged in this pass.
- A real-process local HTTP workload ran **300.256 seconds**, starting with 2,500
  synthetic records and two paced workers. **2,312 requests validated; zero unexpected
  failures and zero external requests.** Correct 401/409/422 responses are included
  as validated rejection cases, not successful writes.
- All **256 acknowledged inserts** survived an abrupt backend kill and restart:
  **2,756 records retained**. A validated snapshot taken while workers were active
  restored with its expected **2,624 records**. Snapshot duration: 0.385s; restart
  plus retained-ID verification: 4.612s; restore/start/checks: 3.418s on this host.
- Matched-answer p50/p95: **370.79/1,095.40 ms**; no-match p95: 1,210.74 ms;
  analytics p95: 485.57 ms; insert p95: 33.83 ms. These are measurements of this
  closed-loop synthetic workload, not production latency or recovery guarantees.
- [Full CI passed](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/actions/runs/50057889470):
  tests/coverage, lint/format, dataset checks, offline browser, retrieval/capacity
  regressions, Docker persistence/recovery and the new 60-second HTTP check.
- The separate CI HTTP run began with 500 records, validated **1,079 requests**,
  retained **120 writes / 620 records** after abrupt restart and restored its
  **560-record** live snapshot. It reported zero unexpected failures/external requests.
- Verified source commit: `9be8ceb5de2be016c52e67b1dfc94251d8ddd661` on `main`.
  Final documentation/evidence-only changes skip redundant CI. Windows runtime code
  was unchanged, so this validation-only update did not rebuild the unsigned EXE.
- Evidence: [local HTTP run](tests/results/http-workload.json),
  [CI HTTP run](tests/results/http-workload-ci.json), [methodology](docs/HTTP_WORKLOAD.md),
  [engineering case study](docs/CASE_STUDY.md).
- Remaining gates: trusted Windows distribution/Smart App Control acceptance,
  target-PC installation, technician-reviewed real records, independent retrieval
  evaluation and an agreed operational workload/recovery policy. No field results
  or 10/10 production certification are claimed; all changes in this pass are free.

## Full-history reporting — previous verification

- SQLite totals/charts now use all matching records in one read snapshot; no schema
  migration, model change, regenerated corpus or additional dependency is required.
- Explorer searches/sorts the full local database and displays 100-record pages
  with exact totals, deterministic ties and reset-to-first-page after filter changes.
- Local full suite: **133 passed; 721/755 core statements = 95.50% coverage**.
  Added 1,205-record API/UI regression tests, older-record discovery, Unicode/literal
  search, pagination, validation, empty stores and concurrent-summary consistency.
- Legacy optional adapter behavior remains explicitly bounded. Independent factory
  validation, sustained workload qualification and trusted Windows distribution
  remain open gates. No 10/10 production certification is claimed.
- Local and CI offline browser acceptance passed with all six pages, logging/import,
  search/fallback, backup and restart. The browser also verified page navigation and
  filter reset. Zero external requests were observed; 502 records persisted.
- [Full CI passed](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/actions/runs/49959844466),
  including 133 tests, retrieval/capacity regressions and Docker build/restart/backup.
- [Actual Windows executable checks passed](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/actions/runs/49959844451),
  including pagination, analytics totals and restart with 502 records retained.
  Publication was held because signatures remain missing; no replacement EXE is
  claimed compatible with Smart App Control.
- Verified source commit: `667f0ef9ce996548f3cab92198e03d545165c012` on `main`.
  [Recorded evidence](tests/results/full-history-verification.json). The final
  documentation/evidence-only commit skips redundant CI. No field results have been supplied.

## Windows executable preview — previous verification and unresolved blocker

**User-reported blocker:** Smart App Control blocked preview 2 on the owner's PC.
The release is unsigned. Windows Server functional acceptance did not establish
Windows 11 Smart App Control compatibility; this remains unresolved.
New build-time auditing checks the wrapper and bundled native binaries and holds
automated publication unless every signature is valid. No paid service or security
policy changes were introduced. [Trust policy and free options](docs/WINDOWS_TRUST.md).
The [existing release audit completed](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/actions/runs/49957176427):
**326 native binaries checked, 247 NotSigned, 79 Valid; outer EXE NotSigned**.
The input SHA-256 matches preview 2. [Per-file evidence](tests/results/windows-trust-preview2.json).
The workflow succeeded at collecting evidence; the signatures did not pass the
publication gate. Smart App Control enforcement remains untested on a target device.
Updated [full CI passed](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/actions/runs/49957176461):
**126 tests, 95.58% core coverage**, lint/format, offline browser, retrieval/capacity
checks and Docker build/restart/backup with 502 records retained.
The [Windows build and runtime checks passed](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/actions/runs/49957176520)
with all six pages, backup and 502 records retained after restart; zero external
requests were observed. Its signature audit again found 247 unsigned native binaries.
**Publication was correctly skipped** and the hold explanation succeeded. No new
release is presented as a fix. Verified source: `b12c5b4612bfa5e296320d4c5838bb9d45ab2fb0`.
Final evidence/documentation-only changes skip a redundant CI run. Free signing
requires external project approval and adequate dependency coverage; no application
has been submitted and no credentials, purchases or Windows policy changes were made.

- Published [Factory-Intelligence-AI.exe](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/releases/download/v0.4.0-windows.2/Factory-Intelligence-AI.exe)
  in [Windows preview 2](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/releases/tag/v0.4.0-windows.2):
  **136,544,286 bytes (130.2 MiB)**, Windows x64, unsigned.
- Built and tested source commit: `15541b82a8773a5c083a820d429736a4157734d3` on `main`.
  [Windows build and packaged acceptance passed](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/actions/runs/49881079608).
  [Full Linux/coverage/offline/Docker CI passed](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/actions/runs/49881079520).
- **120 tests passed; 692/724 core statements covered = 95.58%.** Ruff lint/format,
  dataset validation, retrieval regressions and the concurrent smoke workload passed.
- The actual frozen executable ran on Windows Server 2022 x64 from an unrelated
  working directory with developer Python removed from its PATH. All six browser
  pages, UI incident logging, CSV import, hash search, deterministic citations,
  no-match response, backup command and process restart passed. **502 records retained.**
- External Python socket and browser requests were blocked during acceptance;
  zero external requests were observed. Source-mode launcher checks also passed.
  Docker build, import, restart/recreation and backup/restore passed again with 502 records.
- The first Windows run exposed SQLite handles remaining open until garbage
  collection, which prevented temporary database cleanup. Connections now close
  immediately; two regression tests cover success and error paths. The rebuilt
  executable passed. The failed first build was not published as a release.
- SQLite/cache files live under `%LOCALAPPDATA%\FactoryIntelligenceAI`. The launcher
  forces offline hash/deterministic mode and loopback services. Python is bundled;
  no mandatory API keys, accounts or model download. The disposable self-test leaves
  user records untouched; the backup command refuses existing destinations.
- SHA-256: `97874ac3cfcba4eb70fbab5a2144ab8449444349bffa81b2bc169d3ad9206dfd`.
  Release assets include machine-readable build/acceptance results and checksums.
  Copies: [build](tests/results/windows-build.json), [acceptance](tests/results/windows-verification.json).
  The public download was retrieved independently; its size, SHA-256 and Windows x64 PE headers matched.
- Limitations: unsigned preview; no physical Windows 10/11 or ARM64 test, signing
  certificate, independent factory dataset or production qualification. Real MiniLM
  remains unverified and is excluded from this offline hash-mode distribution.
  The final documentation-only commit skips redundant CI; the binary targets the
  tested source commit above. Existing source/Docker functionality and history remain intact.

## v0.4 local import and capacity — previous verification

- Added dashboard/CLI/API import with preview by default, explicit provenance,
  250-record limits, 2 MiB file limits, strict file validation and atomic commits.
- Duplicate content/IDs, concurrent insert conflicts and malformed files leave
  the rejected batch uncommitted. Optional write-key protection applies to commits.
- Batched NumPy cosine scoring preserves vectors/model identity and metadata filters;
  scalar-oracle regression checks scores and ranking, including zero-vector cases.
- **118 tests passed; 691/723 statements covered = 95.57%**, terminal rounds to 96%.
  Coverage now includes `ingestion` alongside backend/core/database/embeddings/rag.
  One upstream Starlette/httpx warning remains; Streamlit also logs existing width
  deprecation notices during browser acceptance.
- Fresh dependency installation, `pip check`, Ruff lint/format and 500-record dataset
  validation passed. Both retrieval evaluations passed (50 original questions and
  16 targeted cases); the original Hit@3, MRR@5, filter/no-match metrics remain 1.0.
- All six dashboard pages, real CSV preview/confirmation/import, ordinary incident
  logging, evidence exports, backup/restore and backend restart passed with external
  requests denied. **502 records retained; zero external requests observed.**
- Short synthetic concurrent read/write checks at 500 and 2,500 records passed
  with four workers, 24 operations per run, zero errors and all writes retained.
  Throughput improved from 5.87 to 10.57 ops/sec and 1.40 to 2.36 ops/sec respectively.
  [Measured timings and limitations](docs/CAPACITY.md) include slow tail latency;
  this is not sustained, HTTP or factory workload qualification.
- **v0.4 GitHub Actions passed on Ubuntu 24.04**, including all 118 tests, offline
  browser import, retrieval regressions, a smaller concurrent workload, Docker
  build/import/restart/recreation and backup/restore checks. Docker retained **502**
  records. Docker remains unavailable in the editing workspace.
- Verified source commit: `0777e156e9cfce04421d318699232a66bcc2143c` on `main`.
  [Full successful run](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/actions/runs/49814602811).
  The final documentation/evidence-only commit skips a redundant CI rerun.
- No new dependency, model download, dataset regeneration or database migration.
  Real MiniLM and factory-specific/independent production acceptance remain unverified.

Evidence: [pytest](tests/results/pytest.txt), [JUnit](tests/results/junit.xml),
[offline acceptance](tests/results/offline-runtime.json), [capacity](tests/results/capacity.json),
[scalar reference](tests/results/capacity-scalar.json), [import guide](docs/IMPORTING.md).

## v0.3 professional workflow and recovery — historical verification

- Refreshed all six pages with a consistent light interface, navigation shortcuts,
  readable record details, plain-language errors and form guidance.
- Added cited text evidence downloads, stale-search notices, literal rendering of
  incident text, and escaping of common CSV spreadsheet-formula prefixes.
- Added verified SQLite backup/restore commands: committed WAL snapshots, record
  and vector checks, private output permissions on Linux, no overwriting existing files.
- **92 tests passed**, including 15 new recovery, export and workflow tests.
  **593/622 core statements covered = 95.34%**; one upstream deprecation warning.
- Ruff lint/format and dataset validation passed; no dataset regeneration, embedding
  identity change, new dependency or external runtime service was introduced.
- All six pages, evidence download, literal incident text, assisted search, no-match,
  UI insertion and startup against a restored database passed under external request
  denial. **501 records retained; zero external requests observed.**
- Mobile overview at 390 × 844 passed the horizontal overflow check. Real desktop
  and mobile screenshots are saved in `assets/screenshots/v03/`.
- **v0.3 GitHub Actions passed on Ubuntu 24.04**, including Docker image build,
  browser/API access, internal app networking, restart/recreation persistence and
  backup/restore verification inside the container. Docker remains absent locally.
- Published branch: `main`; verified executable commit:
  `52992249ccaf3eaa7432d4579b1436580803934c`.
  [Successful CI run](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/actions/runs/49703331118).
  The final documentation/evidence-only commit skips a redundant CI run.
- Real MiniLM inference remains unverified; no local weights were downloaded.
- Production qualification remains open: real records, held-out evaluation,
  sustained workload, security review and target-machine acceptance are required.
  See [production gates](docs/PRODUCTION_READINESS.md). No 10/10 certification is claimed.

Current evidence: [pytest](tests/results/pytest.txt), [JUnit](tests/results/junit.xml),
[offline runtime](tests/results/offline-runtime.json), [visual verification](assets/README.md).
All backup tests use disposable stores. Existing user data and Git history are preserved.

## v0.2 search and evidence upgrade — historical verification

- Added explicit local typo/wording assistance and a raw-query toggle, direct
  incident-ID lookup, matching-term explanations and evidence grouped by cause.
- Prevented hash matches supported only by a machine name. Preserved the similarity
  threshold, embedding identity, dataset, existing API fields and SQLite records.
- Fresh isolated Python 3.12.16 install from the lock and development requirements;
  `pip check` passed. No added dependencies or model downloads.
- **77 tests passed**, including 12 new tests with socket networking denied.
  One upstream Starlette/httpx deprecation warning remains.
- Core statement coverage: **549/573 = 95.81%** (terminal rounds to 96%).
- Ruff lint/format and 500-record dataset validation passed.
- All six dashboard pages, real browser incident entry, deterministic answers,
  assisted/raw query modes, no-match fallback and exact ID lookup after backend
  restart passed with external server/browser requests blocked. **501 records
  retained; zero external requests observed.**
- The fixed 16-case development regression improved from **7/16 to 16/16**.
  Existing 50-question Hit@3, MRR@5, filter correctness and no-match accuracy remain
  1.0. These synthetic, development-linked cases do not establish industrial accuracy.
- Real MiniLM weights are absent (configured model directory and Hugging Face cache
  checked); real inference remains unverified. Mocked local-only/integrity tests pass.
- Docker is unavailable in this editing workspace, but the **v0.2 GitHub Actions
  run passed** on Ubuntu 24.04: image build, API/browser access, isolated application
  network, backend restart and container recreation, with **501 records retained**.
- Published branch: `main`. Verified code commit:
  `39d803f98ea4aa3e5b736e6c3ef938f4c973342c`.
  [Full successful CI run](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/actions/runs/49699226422).
  The final documentation/evidence-only commit skips a redundant CI rerun.
- Existing history is preserved; a Git bundle and local upgrade branch checkpoint
  protect the pre-upgrade state. No force-push or database migration is required.

Evidence: [pytest](tests/results/pytest.txt), [JUnit](tests/results/junit.xml),
[offline runtime](tests/results/offline-runtime.json),
[upgrade measurements](tests/results/search-upgrade.json),
[targeted before/after report](evaluation/results/query-assistance/SUMMARY.md).
Coverage scope remains backend, core, database, embeddings and rag. External
network denial uses Python socket audit hooks and browser routes, not an OS firewall.
Browser dependencies were installed before offline runtime verification.

## Prior v0.1 verification (historical)

Verification used a fresh, isolated Python 3.12.16 virtual environment on Linux.
Installed `requirements.lock` and `requirements-dev.txt` with pip; `pip check`
reported no broken requirements. No system-site-packages were inherited.

| Check | Observed result |
|---|---|
| Complete automated suite | **65 passed**, one upstream Starlette/httpx deprecation warning |
| Core statement coverage | **491 / 514 statements = 95.53%**, displayed as 96% by pytest |
| Ruff lint and formatting | Passed |
| Bundled dataset validation | Passed, 500 synthetic incidents |
| API endpoints, validation, filtering, errors and citations | Passed automated tests |
| All six local dashboard pages | Passed AppTest and real Chromium acceptance |
| Hash search and deterministic answers with external services disabled | Passed without API keys or accounts |
| UI incident entry and separate backend-process restart | Passed; **501** records retained, including the new incident |
| No-close-match fallback | Passed automated and browser/API acceptance |
| External networking during acceptance | Server non-loopback DNS/connect and external browser requests denied; **zero attempts observed** |
| 50-question hash evaluation | Rerun; Hit Rate@3 1.0, MRR@5 1.0, filter correctness 1.0, no-match accuracy 1.0 |
| Local MiniLM loader and artifact integrity | Mock-tested; **real weights absent, inference unverified** |
| Docker build | Passed on GitHub's Ubuntu 24.04 runner |
| Docker localhost API/browser access | Passed through the fixed-destination gateway |
| Docker volume persistence | Passed; 501 records retained after backend restart and recreation |
| Docker application-network isolation | Passed; both app containers use only the internal network |
| Docker configuration | Inspected; Compose YAML and internal-network, loopback-port and volume assertions passed |
| Target-platform disconnected installation | Documented; no Windows/macOS or clean air-gapped installation claimed |
| Optional cloud adapters | Mock-tested only; disabled for standalone acceptance |

The complete [GitHub quality run](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/actions/runs/49266366044) passed on
Ubuntu 24.04 at commit `946d2134e12688a688b0ca1fd1bb221c87102e74`: 65 tests,
95.53% coverage, fresh dependency installation, lint/format/data checks, all six
local dashboard pages, offline acceptance, benchmark, Docker build and runtime.
The final documentation/evidence commit does not change executable code and skips
an otherwise identical CI rerun.

Coverage is scoped to `backend`, `core`, `database`, `embeddings` and `rag`;
it is not whole-repository or branch coverage. Dashboard behavior is checked
separately. Offline acceptance uses Python server audit hooks and browser routing,
not an OS-wide firewall. Browser dependencies were prepared while connected before
runtime verification. No paid API or model download was used.

Evidence: [pytest output](tests/results/pytest.txt), [JUnit](tests/results/junit.xml),
[offline acceptance](tests/results/offline-runtime.json),
[publication checks](tests/results/publication-checks.json),
[Docker acceptance](tests/results/docker-runtime.json),
[CI verification](tests/results/ci-verification.json) and
[measured evaluation](evaluation/results/hash/SUMMARY.md). The template-linked
benchmark is a regression check, not independent industrial diagnostic accuracy.

## Repository readiness and publishing

- Preserved all five existing commits in a verified pre-publication Git bundle.
- Added contribution and change-history documents; retained the MIT license,
  screenshots, demo recording, dataset, application modules and existing tests.
- Improved setup instructions and ignore rules; kept CI coverage and offline checks.
- Scanned all historical tracked blobs for common credential patterns and private
  home paths. No matches, tracked local databases/venvs/secrets or identical nonempty
  tracked files were found. This is a bounded review, not a guarantee against every
  possible secret format. Reviewed the synthetic-data presentation and capture source.
- Public destination created: https://github.com/Gokul-Vinayagam/factory-intelligence-ai
- Published branch: `main`. All original source commits were imported unchanged
  through a verified bundle and a successful GitHub workflow. Publication uses
  forward commits; no history was rewritten or force-pushed.
- The import workflow completed successfully: [run 49214257310](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/actions/runs/49214257310).
  The original verified source commit is `4d396d54c1c938e625fcf07beacde4e1c1bb3f28`.
- GitHub Actions: the full quality workflow **passed**, including Docker. The
  runner is pinned to Ubuntu 24.04 for compatibility with the prepared Chromium.
  A fixed-destination gateway fixes Docker's internal-network port-publication
  limitation while keeping the backend and dashboard isolated. Docker acceptance
  exercised the overview and copilot in Chromium, API search/answers/abstention,
  insertion, backend restart and container recreation.

## Remaining limitations

Real MiniLM inference needs prepared local weights and semantic dependencies.
Docker passed on GitHub's Linux runner; Docker Desktop on Windows/macOS has not
been exercised. The prior publication recovered from a workspace interruption;
its changes and verification are preserved on GitHub.
The app provides historical evidence, not validated failure forecasts or automatic
machine control. Default single-user local operation is the supported acceptance scope.
Preserve `runtime/` during upgrades; it contains user-added records.

## History provenance

An earlier workspace reset removed the original unsaved tree and Git objects.
The supplied five-commit history records meaningful recovery milestones, not
fabricated original commits. Historical transient test or MiniLM results are not
substituted for the executed verification above. Publication preserves this history.
