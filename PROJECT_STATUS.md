# FACTORY INTELLIGENCE AI — current handoff

Updated: 14 December 2026 (Asia/Kolkata).

## Current result

Recovered offline application implemented. **51 tests passed; 94% measured core
coverage**. Lint and formatting passed. All six dashboard pages rendered in
Streamlit's test harness. Generated and validated 500 SYNTHETIC records; a fresh
50-question hash retrieval benchmark completed. Exact outputs are in
`tests/results/` and `evaluation/results/hash/`.

| Requirement | Status |
|---|---|
| FastAPI, schema validation, error redaction, structured logs | Implemented; tested |
| SQLite persistent insertion, duplicate handling and filtering | Implemented; tested |
| Cached local hash embeddings | Implemented; tested |
| Pinned sentence-transformers MiniLM provider | Implemented; recovery run not repeated |
| Astra vector collection and metadata filters | Implemented; SDK adapter mock-tested |
| Live Astra connection | BLOCKED: no credentials supplied |
| Retrieval, reranking, citations, abstention, downtime range | Implemented; tested |
| Optional compatible LLM selection and deterministic fallback | Implemented; mock-tested; no live LLM call |
| Six-page Streamlit dashboard and incident logging | Implemented; UI rendering and API insertion tested |
| Synthetic dataset and statistics | 500 validated; 125 records per machine |
| Evaluation | 50 questions; JSON, CSV, Markdown and SVG generated |
| Tests, lint and coverage | Passed on recovered source |
| GitHub Actions | Configured; no hosted run claimed |
| Docker and Compose | Files supplied, YAML parsed; runtime unverified (Docker absent) |
| Documentation, logo, hero and diagrams | Included |
| Screenshots and recording | Real desktop/mobile captures and demo recording completed; mobile overflow check passed |
| GitHub push and hosted deployment | BLOCKED: no destination remote/hosting authorization configured |

## Fresh measured benchmark

Hash provider, SQLite exact cosine; threshold 0.32; 500 synthetic records.
Recall@1: 0.0972; Recall@3: 0.2916; Recall@5: 0.4860; Hit Rate@3: 1.0;
MRR@5: 1.0; no-match accuracy: 10/10; filter correctness: 1.0;
positive match rate: 1.0. Mean retrieval latency: 12.1193 ms; p95: 32.896 ms.
These are template-linked regression results, not independent industrial
accuracy or production reliability. See the benchmark report for denominators.

## Recovery note

A workspace reset removed the original unsaved working tree. Source was recovered
from the conversation and saved in checkpoints. Original transient results
(56 passing tests and a MiniLM benchmark) are **not substituted** for recovered
build verification. Current tests have been rerun and their evidence is shipped.
MiniLM's recovered code has not been rerun against downloaded weights, to respect
the request to use fewer credits. The original Git objects were lost; the supplied
bundle contains new, meaningful recovery milestones, not invented old history.

## Budget

Last user-reported balance: 58%. User permitted up to 50 percentage points this
week, then requested lower consumption. Actual coding-credit usage and an updated
balance are not exposed to this agent and cannot be calculated reliably. No paid
embedding or LLM APIs, purchases, upgrades or deployments were used. Local
deterministic fixtures and one recovered verification pass kept costs down.

## Next actions, in priority order

1. Supply the intended GitHub destination; inspect it before publishing these commits.
2. Supply Astra endpoint/token through private environment configuration; run setup,
   explicit seed and measured live smoke checks.
3. Recheck the pinned semantic provider on the deployment host, then calibrate
   retrieval and abstention on independent positive and hard negative questions.
4. Run Docker/Compose on a Docker-equipped host and deploy only after health checks.
5. Add per-user authentication, authorization, rate limits and operational controls
   before exposing real incident records or accepting multiple concurrent writers.

