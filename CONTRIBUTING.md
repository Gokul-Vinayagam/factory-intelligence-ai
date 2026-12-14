# Contributing

Keep changes small and preserve the standalone architecture in [AGENTS.md](AGENTS.md).
SQLite, hash embeddings and deterministic evidence generation must continue working
without accounts, API keys or external network access. Optional integrations must
remain explicitly enabled. Never silently change the model used by existing vectors.

## Development setup

Use Python 3.12. From a clone of this repository, create and activate a virtual
environment as described in [README.md](README.md), then run:

```bash
python -m pip install -r requirements.lock -r requirements-dev.txt
python -m pip check
ruff check .
ruff format --check .
python -m scripts.validate_data
pytest --cov --cov-report=term --cov-report=xml --cov-fail-under=80
```

The cloud SDK is installed only for adapter mock tests; tests need no cloud account.
For changes affecting runtime, networking or the dashboard, prepare Chromium once
on a connected machine, then run the real acceptance check:

```bash
python -m playwright install chromium --only-shell
python -m scripts.verify_offline
```

Linux machines missing browser libraries can use `python -m playwright install
--with-deps chromium --only-shell` during connected preparation. Acceptance creates
temporary databases, uses ports 8000 and 8501, and must be run with those ports free.
It denies external server connections and browser page requests. It does not replace
an OS firewall audit. Do not download models to run the hash acceptance checks.

## Pull requests

- Explain the concrete problem, resulting behavior and checks actually executed.
- Add focused regression tests for behavior changes. Rerun the complete suite after fixes.
- Keep the synthetic dataset and existing screenshots unless the change requires updates.
- Update deployment instructions when setup changes, and report unverified platforms honestly.
- Preserve meaningful Git history; do not commit `.env`, secrets, real incident records,
  databases, virtual environments, downloaded models or wheel caches.

Use only synthetic or explicitly sanitized examples in issues and pull requests.
Report a suspected credential exposure privately to the repository owner rather than
posting the credential in an issue. Contributions are under the repository's MIT license.
