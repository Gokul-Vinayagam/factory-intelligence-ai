# Permanent standalone requirement

- Preserve SQLite as the default, primary persistent database.
- Normal runtime must work without internet, API keys, cloud accounts or external authentication.
- Keep OFFLINE_MODE enabled by default. Reject cloud providers in this mode; never silently enable them.
- Preserve zero-download hash embeddings and deterministic, evidence-grounded answers.
- Semantic runtime may load only verified local model artifacts. Never download weights automatically.
- Never silently change an embedding identity over existing vectors. Preserve user records across restarts and upgrades.
- Never transmit incident records or technician questions to external services automatically.
- Keep all six dashboard pages functional through the local backend. Keep telemetry and address autodetection off.
- Cloud adapters are optional legacy extensions, not installation or acceptance requirements.
- Prefer minimal incremental changes. Do not rebuild working features or regenerate datasets unnecessarily.
- Run pytest after relevant changes. For runtime/network changes also run scripts.verify_offline with preinstalled browser dependencies.
- Distinguish tested hash-mode acceptance from mocked MiniLM loader checks and unverified Docker/platform installations.
- Keep README.md, PROJECT_STATUS.md and docs/DEPLOYMENT.md consistent with actual verification.
