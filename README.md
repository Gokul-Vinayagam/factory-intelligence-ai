![Factory Intelligence AI](assets/hero.svg)

# FACTORY INTELLIGENCE AI

**AI-Powered Industrial Breakdown Intelligence & Predictive Maintenance Assistant.**

An evidence-first maintenance portfolio application for CNC machines, conveyors,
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

## Features

- Six Streamlit pages: Executive Overview, AI Breakdown Copilot, Incident Explorer,
  Log New Incident, Analytics and System Health.
- FastAPI with Pydantic validation, structured logging, health checks and optional write-key authentication.
- Persistent SQLite demo mode and AstraPy 2.3+ vector collection adapter.
- Cached local embeddings: zero-download lexical hash baseline or pinned MiniLM semantic model.
- Machine, severity, downtime and date filters; vector candidates plus application-level reranking.
- Retrieved incident citations, constrained optional LLM selection, deterministic fallback and no-match responses.
- 500 seeded synthetic incidents, 50 evaluation questions, measured JSON/CSV/Markdown/SVG reports.
- Offline pytest coverage, UI rendering tests, GitHub Actions, non-root Docker image and Compose.

## Architecture

![Architecture](assets/architecture.svg)

Streamlit calls FastAPI. The service selects a repository, embedder and evidence
selector. Retrieval applies metadata filters before cosine search. The rank score
is 85% raw cosine and 15% query-token overlap. A configurable similarity gate
controls abstention. An optional compatible LLM can select only retrieved IDs;
historical actions and numerical estimates are composed from validated records.

![RAG pipeline](assets/rag-pipeline.svg)

## Start locally

Requires Python 3.12 (recommended). Run commands from the project root.

```bash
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
`runtime/`. To configure other providers, copy `.env.example` to `.env`.

For semantic search, install CPU PyTorch and `requirements-semantic.txt`, set
`EMBEDDING_PROVIDER=sentence-transformers`, then use a **new SQLite path or Astra
collection** and reingest. Changing the model or revision must not reuse a store
containing incompatible vectors. The first model download needs network access.

## Astra, LLM and deployment

See [deployment and Astra setup](docs/DEPLOYMENT.md) for exact configuration.
Supply `ASTRA_DB_API_ENDPOINT` and `ASTRA_DB_APPLICATION_TOKEN`; provision using
`python -m scripts.setup_astra`, then explicitly seed with
`python -m scripts.seed --allow-astra`. No live Astra connection is claimed without
credentials. Mock adapter tests validate calls, not remote availability.

The optional `openai-compatible` LLM provider accepts a base URL, model and API key.
It selects evidence IDs only. Invalid citations or provider failures fall back to
deterministic evidence composition. A ChatGPT subscription does not imply API access.

```bash
docker compose up --build
```

Docker Compose v2.24+ starts both services, seeds an empty local database and
persists it in a named volume. Default host ports are bound to localhost.
Docker build/startup remains unverified where Docker is unavailable.

## Evaluation and tests

```bash
pip install -r requirements-dev.txt
ruff check .
ruff format --check .
pytest --cov --cov-report=term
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

## Visuals

![Real dashboard screenshot](assets/screenshots/overview.png)

![Actual demo recording](assets/demo.gif)

The original SVG identity and diagrams are reproducible with
`python -m scripts.build_assets`. Real screenshots and recordings, when captured,
are listed in [visual verification](assets/README.md). No mock UI image is presented
as a screenshot. Capture with `python -m scripts.capture_demo` after installing
Playwright Chromium; it starts and stops its own local servers.

## Limitations and next steps

- The 500 records are variations of 20 templates, not 500 independent failure modes.
- Hash mode is lexical; semantic mode uses a local transformer. Neither proves a diagnosis.
- Downtime requires three coherent retrieved records and reports min/max, not a calibrated prediction.
- Dashboard analytics cover a bounded 1,000-record snapshot. Astra snapshot ordering is not globally newest-first.
- Astra ID uniqueness is atomic; content-duplicate prechecks can race across concurrent different-ID writes.
- Public deployments need authenticated users, rate limiting, TLS, tenant isolation and operational monitoring.
- Build current verification status is recorded in [PROJECT_STATUS.md](PROJECT_STATUS.md).
- Future work: independently labelled technician questions, hard negatives, temporal evaluation,
  better abstention calibration, authenticated ingestion, operational analytics and sensor-derived forecasting.

Maintenance decisions must be validated by qualified personnel and applicable
machine safety procedures. The software never controls equipment.

## Repository layout

`app/` dashboard components · `backend/` API and schemas · `core/` configuration
and logging · `database/` adapters · `embeddings/` cache and providers · `rag/`
retrieval and evidence composition · `data/` synthetic fixtures · `evaluation/`
questions and measured reports · `tests/` offline verification · `docs/` deployment.

MIT licensed. No GitHub publication or hosted deployment is claimed by this archive.
