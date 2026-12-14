# Changelog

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
