![Factory Intelligence AI](assets/hero.svg)

# FACTORY INTELLIGENCE AI

**Standalone maintenance intelligence with local search and cited evidence.**

A standalone, evidence-first maintenance application for CNC machines, conveyors,
industrial presses and air compressors. A technician describes symptoms; the app
retrieves similar incident records, exposes documented causes and historical
actions, and computes a downtime range only when the retrieved evidence supports it.

The predictive-maintenance theme refers to decision support. This version does
not forecast failures from sensor telemetry or contain a validated predictive model.

> All maintenance incident records supplied with this project are synthetic and were generated for software demonstration and evaluation. They do not represent verified industrial maintenance records.

## Why this project

Maintenance knowledge is often scattered across logs and inconsistent descriptions.
This application demonstrates how validated records, vector retrieval, metadata
filters, citations and explicit abstention can make that knowledge inspectable.
Historical fixes are observations, not guaranteed safe repair procedures.

For a technical review, read the [engineering case study](docs/CASE_STUDY.md),
[executed verification results](PROJECT_STATUS.md) and
[production acceptance gates](docs/PRODUCTION_READINESS.md). The case study explains
the design tradeoffs, defects found during testing and unresolved release limits.

## Standalone by default — permanent architecture

SQLite is the permanent primary database. FastAPI and Streamlit run locally;
incidents, queries and embeddings stay on your machine. **No Astra account, cloud
database, API key, external authentication or internet connection is required
during normal runtime.** All six pages use this same local backend.

`OFFLINE_MODE=true` (the default) rejects external database and LLM providers.
Hash embeddings require no model download, and evidence answers are deterministic,
not an external LLM response. Telemetry and Streamlit address autodetection are
disabled by local startup settings. The dashboard rejects remote backend URLs;
the API reference at `/docs` is served locally without CDN scripts.

Python and dependencies must first be installed. For a disconnected machine,
prepare wheels and optional model weights on a connected machine in advance.
See [the offline installation procedure](docs/DEPLOYMENT.md).

## Features

- Full-history SQLite analytics and paginated incident browsing with exact counts,
  database-wide literal search and stable sorting.
- Preview-first CSV/JSON import with explicit source labels, duplicate checks and atomic SQLite commits.
- Batched cosine scoring with measured concurrent workload results and documented capacity limits.
- A clear, responsive maintenance workspace with quick navigation, readable source records and plain-language errors.
- Verified SQLite backup and recovery to a new file; existing databases are never overwritten.
- Downloadable, cited evidence briefs and CSV export with formula escaping.
- Six Streamlit pages: Executive Overview, AI Breakdown Copilot, Incident Explorer,
  Log New Incident, Analytics and System Health.
- FastAPI with Pydantic validation, structured logging, health checks and optional write-key authentication.
- Persistent local SQLite primary database; legacy Astra adapter is optional and disabled.
- Cached local embeddings: zero-download lexical hash baseline or pinned MiniLM semantic model.
- Machine, severity, downtime and date filters; vector candidates plus application-level reranking.
- Local wording assistance for common typos and abbreviations (ATC, photoeye), with a raw-query toggle.
- Direct incident-ID lookup, hard filters, matching-term explanations and disclosed query substitutions.
- Evidence grouped by machine/cause, with source counts and warnings when retrieved causes differ.
- Retrieved incident citations, constrained optional LLM selection, deterministic fallback and no-match responses.
- 500 seeded synthetic incidents, 50 evaluation questions, measured JSON/CSV/Markdown/SVG reports.
- Offline pytest coverage, UI rendering tests, GitHub Actions, non-root Docker image and Compose.

## Architecture

![Architecture](assets/architecture.svg)

Streamlit calls FastAPI. The service selects a repository, embedder and evidence
selector. Retrieval applies metadata filters before cosine search. The rank score
is 85% cosine and 15% query-token overlap. With wording assistance enabled, the
original and explicitly normalized query each use the existing embedding model;
results merge by best score without duplicate records. Machine-name overlap alone
cannot qualify a hash match. Exact incident-ID queries use a direct, filtered lookup
whose score is labeled separately from cosine. A configurable similarity gate
controls symptom-search abstention. An optional compatible LLM can select only retrieved IDs;
historical actions and numerical estimates are composed from validated records.

![RAG pipeline](assets/rag-pipeline.svg)

## Bring in local history (v0.4)

Open **Log New Incident → Import existing records**, download the CSV template,
and preview a file before confirming its import. Batches are limited to 250 records
and dashboard/CLI files to 2 MiB. No partial incident batch is saved on conflict.
Source labels are required; user-supplied records remain unverified. The CLI and
API support the same local workflow. See [import format and safeguards](docs/IMPORTING.md).

Batched cosine scoring improved throughput in a short four-worker synthetic check:
5.87 → 10.57 operations/sec at 500 records, and 1.40 → 2.36 at 2,500 records.
[Measured workload results and limits](docs/CAPACITY.md) include tail latency and
reproduction commands. This is not a sustained production or HTTP load guarantee.

## Maintenance workflow (v0.3)

Use the overview shortcuts to investigate a fault, browse records or log an
observation. The copilot explains source strength, warns when an edited question
needs a fresh search, and exports a plain-text brief with citations and limitations.
The explorer presents readable symptoms and historical actions; technical JSON
stays in a separate expander. All incident text is displayed as text, not active
Markdown. System Health includes local backup and recovery guidance.

See [backup and recovery](docs/DEPLOYMENT.md#verified-backup-and-recovery-v03)
and the [production readiness gates](docs/PRODUCTION_READINESS.md). The supported
scope is a supervised single-user local pilot. Real industrial diagnostic accuracy,
shared deployment and target-platform acceptance remain to be established.

## Smarter offline search (v0.2)

Try `spindel vibratoin`, `ATC stalls between pockets`, or `SYN-0001` in the copilot.
The local vocabulary corrects a bounded set of word forms, typos and abbreviations;
it does not infer missing causes or perform general language understanding. The UI
discloses substitutions and matching record terms. Uncheck **Assist with common
wording and abbreviations** (API: `query_assistance: false`) to search the raw wording.
Incident-ID lookup remains available and respects every filter.

Cause groups summarize only the retrieved records, not the entire database. Each
range needs at least three records from the same machine/cause group. Mixed groups
never produce a combined downtime estimate. Counts are not independent validation
or diagnosis probabilities, especially for the supplied synthetic scenarios.

The [16-case development regression](evaluation/results/query-assistance/SUMMARY.md)
improved from 7/16 to 16/16 on the unchanged dataset. This is a small targeted
regression set, not measured industrial diagnostic accuracy. Existing SQLite stores
and embedding identities are preserved; no reindexing or model download is needed.

## Windows executable

> **Smart App Control blocker reported:** the current unsigned preview was blocked
> on the owner's PC. Functional Windows runner tests passed, but Windows 11 trust is
> not verified. Automated publication now requires valid signatures on the EXE and
> its bundled native binaries. See [code signing policy and free options](docs/WINDOWS_TRUST.md).

[Download Factory-Intelligence-AI.exe](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/releases/download/v0.4.0-windows.2/Factory-Intelligence-AI.exe)
— Windows x64, 130.2 MiB, unsigned preview. Double-click and keep the console open;
the local dashboard opens in your browser. Python and offline hash-mode dependencies
are bundled. No Python install, API key or runtime internet connection is required.
Records persist in `%LOCALAPPDATA%\FactoryIntelligenceAI`.

The actual executable passed all six pages, logging/import, backup and restart checks
on Windows Server 2022, retaining 502 records with external requests blocked.
Physical Windows 10/11 machines remain unverified. See [Windows instructions](docs/WINDOWS_EXE.md),
[checksums and release evidence](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/releases/tag/v0.4.0-windows.2)
and [verification status](PROJECT_STATUS.md).

## Start locally

Requires Python 3.12 (recommended). Run commands from the project root.

```bash
git clone https://github.com/Gokul-Vinayagam/factory-intelligence-ai.git
cd factory-intelligence-ai
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell instead: .venv\Scripts\Activate.ps1
pip install -r requirements.lock
python -m scripts.validate_data
python -m scripts.seed
uvicorn backend.api.main:app --host 127.0.0.1 --port 8000
```

In a second activated terminal:

```bash
streamlit run streamlit_app.py
```

Open [the dashboard](http://localhost:8501) or [API documentation](http://localhost:8000/docs).
The default mode needs no credentials or paid APIs. Data and vectors persist in
`runtime/` across process and machine restarts. Keep this directory when upgrading.
Relative data paths resolve against the project root, independently of your shell's
working directory. Copy `.env.example` to `.env` only if customization is needed.
For automatic first-run seeding, use `python -m scripts.run_backend` instead of
the seed and uvicorn commands; it seeds only an empty SQLite database.

For semantic search, prepare CPU dependencies and local MiniLM weights in advance
with `python -m scripts.prepare_model --download` on a connected preparation
machine. Then set `EMBEDDING_PROVIDER=sentence-transformers` and
`EMBEDDING_MODEL_PATH` to the copied model directory. Runtime uses
`local_files_only=True`, verifies the artifact's hashes and never downloads or
silently falls back to another model. Missing or modified weights fail clearly.
Use a **new SQLite path** and reingest when changing embedding identities. Existing
hash stores remain compatible; legacy MiniLM stores require explicit reembedding
because local artifact hashes are now part of their identity.

## Use the dashboard

1. Open **AI Breakdown Copilot** and search for `CNC spindle bearing vibration`.
2. Inspect cited incidents and historical actions; use machine and severity filters
   to narrow the evidence. An unrelated question receives the no-close-match response.
3. Open **Log New Incident**, enter documented observations and save. The record
   becomes searchable in **Incident Explorer** and survives backend restarts.
4. Use **Executive Overview**, **Analytics** and **System Health** to inspect local
   records, downtime summaries and configuration.

## Optional legacy integrations

Existing Astra and compatible-LLM adapters are retained for explicit optional use,
not as dependencies of the standalone product. `astrapy` is no longer part of
the base installation. Both adapters are rejected with `OFFLINE_MODE=true`.
Enabling them requires an explicit change to `OFFLINE_MODE=false` plus provider
selection and configuration, and abandons the offline guarantee. Cloud adapters
can transmit records/questions when enabled; never enable them unintentionally.
See the optional-integration section of [deployment documentation](docs/DEPLOYMENT.md).

## Local Docker

```bash
docker compose up --build
```

Docker Compose v2.24+ starts the API, dashboard and a small local gateway, seeds an
empty database and persists it in a named volume. The API and dashboard stay on
an internal network. Only the gateway publishes localhost ports 8000 and 8501;
it forwards TCP traffic to these two fixed internal services, including WebSockets. Compose forces SQLite, deterministic
answers and offline mode. Prebuilt images can be transferred using `docker save`
and `docker load`. Docker build, localhost browser/API access and SQLite persistence through restart
and container recreation passed on GitHub's Ubuntu 24.04 runner.
See [PROJECT_STATUS.md](PROJECT_STATUS.md) for evidence and platform limits.

## Evaluation and tests

```bash
pip install -r requirements.lock -r requirements-dev.txt
ruff check .
ruff format --check .
pytest --cov --cov-report=term
# One-time connected setup for browser acceptance (not application runtime):
python -m playwright install chromium --only-shell
# On Linux, missing browser OS libraries may require playwright install --with-deps.
python -m scripts.verify_offline
python -m evaluation.run
# Optional after installing semantic dependencies:
python -m evaluation.run --provider sentence-transformers --output evaluation/results/minilm
```

Read the [actual benchmark report](evaluation/results/hash/SUMMARY.md) and
[test results](tests/results/pytest.txt). Recall@1/3/5 uses **all relevant IDs** as
the denominator; Hit Rate@3 and MRR measure different properties. Timings include
query embedding, with document embeddings already computed. Filter correctness,
positive-match rate and no-match detection are also reported.

The 40 positive questions and 10 out-of-domain negatives are a template-linked
regression set, not an independent industrial benchmark. Subjective answer quality,
hard in-domain abstention, live Astra performance and production reliability are
not established by these numbers. All results refer to the recorded run and provider.

**Current verification (HTTP and recovery):** 135 tests passed; 95.50% core statement coverage (rounded to
95% in the terminal report; scope now includes `ingestion`). A clean Python 3.12 dependency installation and
`pip check` also passed. The real offline
acceptance run exercised all six pages, UI incident logging, search, deterministic
answers, abstention and a separate backend process restart with persisted data.
Python server egress and external browser requests were denied; zero external
attempts were observed. [Machine-readable evidence](tests/results/offline-runtime.json).
The v0.4 browser run also verified CSV preview/confirmation/import and retention of
502 records after backup restoration and backend restart. Batched scoring passed
both retrieval regressions and a short concurrent synthetic workload.
A separate [five-minute HTTP/recovery check](docs/HTTP_WORKLOAD.md) validated 2,312
requests on 2,500 starting records with zero unexpected failures; all 256 new records
survived an abrupt restart. This paced synthetic experiment is not a factory SLA.
[The latest CI run](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/actions/runs/50057889470) passed all checks, including Docker build, bulk import, restart/recreation persistence and backup/restore with 502 records retained. Verified code: `9be8ceb`; the final documentation/evidence-only update skips redundant CI. Local-only MiniLM loading and
artifact integrity are unit-tested with a mocked model; real MiniLM inference and
platform-specific disconnected installation remain unverified.

## Visuals

![Current maintenance workspace](assets/screenshots/v03/overview.png)

![Evidence review workspace](assets/screenshots/v03/copilot.png)

The [earlier recorded demo](assets/demo.gif) shows v0.1 functionality; its appearance predates the v0.3 redesign.

The original SVG identity and diagrams are reproducible with
`python -m scripts.build_assets`. Real screenshots and recordings, when captured,
are listed in [visual verification](assets/README.md). No mock UI image is presented
as a screenshot. Capture with `python -m scripts.capture_demo` after installing
Playwright Chromium; it starts and stops its own local servers.

## Limitations and next steps

- The 500 records are variations of 20 templates, not 500 independent failure modes.
- Hash mode is lexical; semantic mode uses a local transformer. Neither proves a diagnosis.
- Downtime requires three coherent retrieved records and reports min/max, not a calibrated prediction.
- SQLite dashboard analytics cover all matching records; the root-cause table shows the top 20 groups. Explorer displays 100 records per page and exports only the current page. The optional Astra adapter remains bounded at 1,000 records; its snapshot ordering is not globally newest-first.
- Astra ID uniqueness is atomic; content-duplicate prechecks can race across concurrent different-ID writes.
- Public deployments need authenticated users, rate limiting, TLS, tenant isolation and operational monitoring.
- Build current verification status is recorded in [PROJECT_STATUS.md](PROJECT_STATUS.md).
- Future work: independently labelled technician questions, hard negatives, temporal evaluation,
  better abstention calibration, authenticated ingestion, operational analytics and sensor-derived forecasting.

Maintenance decisions must be validated by qualified personnel and applicable
machine safety procedures. The software never controls equipment.

## Technology and repository layout

| Area | Technology | Source |
|---|---|---|
| Dashboard | Streamlit, pandas, Altair | `streamlit_app.py`, `app/` |
| API and validation | FastAPI, Pydantic, Uvicorn | `backend/`, `core/` |
| Persistent storage | SQLite with WAL; optional legacy Astra adapter | `database/` |
| Local retrieval | scikit-learn hash vectors; optional local MiniLM | `embeddings/`, `rag/` |
| Demonstration and evaluation | 500 synthetic records, 50 questions | `data/`, `evaluation/` |
| Verification | pytest, coverage.py, Streamlit AppTest, Playwright | `tests/`, `scripts/verify_offline.py` |
| Deployment | Docker Compose, GitHub Actions | `Dockerfile`, `docker-compose.yml`, `.github/`, `docs/` |

See [CONTRIBUTING.md](CONTRIBUTING.md) for development checks and
[CHANGELOG.md](CHANGELOG.md) for recorded changes. Licensed under the [MIT License](LICENSE).
Publishing source on GitHub does not host the application or make runtime depend on GitHub.
