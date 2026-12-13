# FACTORY INTELLIGENCE AI — standalone handoff

Updated: 14 December 2026 (Asia/Kolkata).

## Permanent architecture

SQLite is the primary persistent database. Default operation must require no
internet, cloud account/database, API key, external authentication or external LLM.
All six pages use local FastAPI, local embeddings and deterministic evidence.
Preserve this permanent requirement in future work.

## Completed changes

Existing SQLite, dataset, RAG and dashboard features were preserved. Added default
OFFLINE_MODE=true, cloud-provider rejection, local-only verified MiniLM loading,
explicit online model preparation, local backend validation, localhost startup,
local API docs, optional-only Astra dependency and offline Docker configuration.
Documented platform-matched wheel preparation, offline installation, model transfer,
image transfer, data backups and explicit vector migration. No dataset regeneration.

## Actual verification

**65 tests passed; 96% core coverage.** Existing tests and new offline tests ran.
Real acceptance passed all six pages, UI logging, search, deterministic answers,
no-match handling and separate backend-process restart. The temporary SQLite store
retained 501 records. Server non-loopback DNS/socket operations and external
browser page requests were denied; zero external attempts were observed.
Evidence: tests/results/pytest.txt, junit.xml and offline-runtime.json.

| Scope | Status |
|---|---|
| Local hash runtime without API keys/accounts | Passed with external requests denied |
| SQLite persistence after process restart | Passed, including UI-added incident |
| Existing search, filters, citations, downtime and dashboard | Tests passed |
| Local MiniLM loading options and artifact integrity | Mock-tested; real weights not exercised this turn |
| Disconnected Python/wheel installation | Documented; not tested on clean target OS |
| Docker runtime/network/volume behavior | Unverified: Docker unavailable |
| Optional cloud integrations | Retained, disabled; not acceptance gates |
| GitHub/hosted deployment | Not required for standalone use; not performed |

The prior 50-question hash benchmark remains in evaluation/results/hash. Retrieval
logic and dataset did not change, so it was not rerun. These template-linked
metrics are not independent industrial accuracy or failure-forecasting claims.

## Recovery note

A workspace reset removed the original unsaved working tree. Source was recovered
from the conversation and saved in checkpoints. Original transient results
(56 passing tests and a MiniLM benchmark) are **not substituted** for recovered
build verification. Current tests have been rerun and their evidence is shipped.
MiniLM's recovered code has not been rerun against downloaded weights, to respect
the request to use fewer credits. The original Git objects were lost; the supplied
bundle contains new, meaningful recovery milestones, not invented old history.

## Cost and next steps

The current credit percentage was not supplied (latest prompt has a placeholder).
Actual platform credit usage cannot be measured here. Changes were incremental;
no model weights, paid APIs or cloud infrastructure were used for this change.

The standalone hash-mode acceptance criterion is verified on this host. Optional
next checks are a clean offline install on the target platform, Docker execution
on a Docker-equipped machine, and real MiniLM inference with prepared weights.
None requires Astra or an external LLM. Preserve runtime/ when upgrading.
