# Standalone installation and operation

The permanent primary architecture is local Streamlit → local FastAPI → SQLite,
local embeddings and deterministic evidence composition. No account, API key,
external authentication, external database or internet is needed at runtime.

## Normal installation on a connected machine

Use Python 3.12 and run commands from the project root:

```bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell instead: .venv\Scripts\Activate.ps1
pip install -r requirements.lock
python -m scripts.run_backend
```

In a second activated terminal: `streamlit run streamlit_app.py`.
Open http://127.0.0.1:8501. Local API reference: http://127.0.0.1:8000/docs.
The first backend start seeds an empty database; subsequent starts preserve records.
No `.env` file is required. Defaults are SQLite, hash embeddings, deterministic
answers and `OFFLINE_MODE=true`. Local single-user operation needs no password/key.

## Install on a disconnected machine

An offline machine still needs Python and compatible dependency files. Prepare
on a connected machine matching the target **OS, CPU architecture and Python
minor version**. Linux wheels are not a Windows installer.

On the connected preparation machine:

```bash
python -m pip download --only-binary=:all: -r requirements.lock --dest wheelhouse
```

Copy the source, lock, complete wheelhouse and a suitable Python installer to the
disconnected machine. Install Python, create/activate a virtual environment, then:

```bash
python -m pip install --no-index --find-links wheelhouse -r requirements.lock
python -m scripts.run_backend
# Second terminal:
streamlit run streamlit_app.py
```

Hash mode needs **no model files or downloads**. Do not run package/model download
commands or a Docker build requiring downloads during offline runtime. If a wheel
is unavailable, prepare/build it on a matching connected machine first. This source
archive does not bundle Python, wheels, Docker images or real MiniLM weights.
Platform-specific air-gapped installation is documented, not claimed tested on
every platform.

## Optional local MiniLM semantic embeddings

MiniLM runs on your CPU. Prepare dependencies and weights before disconnecting:

1. Create a clean preparation venv on a matching connected machine.
2. Install CPU PyTorch: `pip install torch --index-url https://download.pytorch.org/whl/cpu`.
3. Install `pip install -r requirements-semantic.txt`.
4. Run `python -m scripts.prepare_model --download`. This explicit online step is
   never called by the app. The pinned public MiniLM revision requires no account
   or token. Verified existing artifacts are reused; incomplete directories fail.
5. Freeze the environment: `pip freeze > requirements-offline-semantic.lock`.
   Download its wheels: `pip download --only-binary=:all: --extra-index-url https://download.pytorch.org/whl/cpu -r requirements-offline-semantic.lock --dest wheelhouse`.
6. Transfer the frozen lock, wheels and complete `models/all-MiniLM-L6-v2/`
   directory. Install using `pip install --no-index --find-links wheelhouse -r requirements-offline-semantic.lock`.
7. Configure `.env`:

```dotenv
OFFLINE_MODE=true
DATABASE_PROVIDER=sqlite
LLM_PROVIDER=deterministic
EMBEDDING_PROVIDER=sentence-transformers
EMBEDDING_MODEL_PATH=models/all-MiniLM-L6-v2
SQLITE_PATH=runtime/incidents-minilm.db
```

Keep the default model/revision/dimension unless deliberately preparing a different
compatible artifact. `factory-model.json` records model, revision, dimension and
file SHA-256 hashes. Runtime verifies them, passes only the local directory to
SentenceTransformer, sets `local_files_only=True`, and disables remote code,
Hub access and telemetry. Missing or modified files fail clearly. Content identity
joins the vector-cache/database identity. Relocating identical weights is safe;
changing weights changes the identity.

**Never change models in place over existing vectors.** Hash stores stay compatible.
Legacy MiniLM stores require an explicit new store and reembedding because their
old identity did not include artifact hashes. `python -m scripts.seed` reembeds the
bundled data; user-added records must also be exported and reinserted explicitly.
Keep the old database until migration is verified. No automatic migration/deletion.

The local loader and integrity checks are unit-tested with mocks. No real MiniLM
weights were found in the project model directory or the local Hugging Face cache
during publication verification. No model was downloaded, and real inference remains
unverified. Verify it on the target host before claiming semantic-mode acceptance.

Official loader reference: https://sbert.net/docs/package_reference/sentence_transformer/model.html

## Persistence and privacy

`runtime/incidents.db` stores records/vectors; `runtime/embeddings.db` is the cache.
Relative paths resolve against the project root. Restarting does not reset files.
For a simple consistent backup, stop the backend and copy the entire `runtime/`
directory. Do not delete it, overwrite it with a fresh archive, or run
`docker compose down -v` if you need the records. Protect local files with normal
OS permissions and disk encryption as appropriate.

Default servers bind to loopback. Telemetry is disabled, Streamlit's browser
address is explicit, and API docs have no CDN scripts. Offline mode rejects remote
backend URLs; Docker alone allows the fixed `backend` service for internal traffic.
No questions or incident records go to third parties in default operation.
No write key is required locally. `.env`, secrets, runtime databases, wheel caches
and model directories are excluded from Git.

## Docker, including disconnected operation

On a connected preparation machine with Docker and Compose v2.24+:

```bash
docker compose build
docker compose up
```

All three containers use `factory-intelligence-ai:standalone`. The image includes hash
mode and no mandatory cloud SDK. Compose forces SQLite/deterministic/offline mode,
uses a persistent named volume and an internal network for the API/dashboard.
Docker does not publish ports for internal-only networks, so a small gateway joins
that network and a separate ingress bridge. It publishes only localhost ports and
forwards to the fixed `backend:8000` and `dashboard:8501` destinations. It is not an
open proxy and does not accept arbitrary upstream URLs. No extra image or package
is required. Containers run as a non-root user; the gateway has a read-only
filesystem and no Linux capabilities. SQLite is seeded only when empty.

Prepare an offline target by transferring a prebuilt image:

```bash
# Connected machine:
docker save factory-intelligence-ai:standalone -o factory-intelligence-ai-image.tar
# Disconnected machine after transferring the image and Compose file:
docker load -i factory-intelligence-ai-image.tar
docker compose up --no-build --pull never
```

Docker itself must already be installed. An offline source build also needs its
base image and wheels locally; source alone does not supply them. The default image
omits semantic dependencies/weights. A semantic variant must prepare these and mount
its model read-only. Docker is unavailable in the editing workspace. GitHub CI passed image build,
localhost browser/API checks, app-network isolation and volume persistence after
backend restart and recreation on Ubuntu 24.04. Docker Desktop on Windows/macOS
remains unverified. See [PROJECT_STATUS.md](../PROJECT_STATUS.md) and the linked run.

## Verification

`pytest --cov` runs the existing suite plus offline tests: no credentials/cloud SDKs,
network-denied deterministic answers and abstention, six-page rendering, remote-URL
rejection, model artifact/loader checks and fresh-interpreter persistence.

For browser acceptance, install `requirements.lock` and `requirements-dev.txt`, then
prepare Chromium with `python -m playwright install chromium --only-shell` on a
connected machine. Linux hosts missing browser OS libraries may need the additional
`--with-deps` option. Keep ports 8000 and 8501 free and run
`python -m scripts.verify_offline`. It uses temporary data, denies server
non-loopback DNS/socket attempts, blocks external browser page requests, logs an
incident through the UI, restarts FastAPI and verifies 501 persisted records.
Evidence is in `tests/results/offline-runtime.json`. This passed in hash mode with
zero observed external attempts. It is application-level denial, not an OS-wide
firewall audit. It never modifies the user's incident database.

For Docker acceptance on a Docker-equipped development machine or CI runner, run
`python -m scripts.verify_docker` from a clean checkout with no custom `.env` and
ports 8000/8501 free. It requires dev dependencies and prepared Chromium. It builds
the image, starts a uniquely named disposable Compose project, checks API search,
answers and fallback, inserts an incident, restarts and recreates the backend container and checks
501 retained records. It also verifies both app containers use only the internal network. It also exercises the container dashboard in Chromium. The
temporary project and its own volume are removed afterwards. Results are written
to `tests/results/docker-runtime.json` only on success. This check is included in CI;
see PROJECT_STATUS.md and the linked workflow runs for observed results.

## Optional legacy integrations — outside standalone acceptance

Existing Astra and compatible-LLM adapters remain optional and disabled. Keep
`OFFLINE_MODE=true` for local use. No connected integration is an acceptance gate.

For intentional Astra use: install `requirements-cloud.txt`, set
`OFFLINE_MODE=false`, `DATABASE_PROVIDER=astra`, endpoint/token/keyspace/collection,
then explicitly run `scripts.setup_astra` and `scripts.seed --allow-astra`.
No live Astra verification is claimed; existing adapter mock tests remain.

For intentional external inference: set `OFFLINE_MODE=false`,
`LLM_PROVIDER=openai-compatible`, URL/model and any required key. It sends the
question and selected evidence to the configured endpoint, outside the standalone
privacy guarantee. Invalid output still falls back to evidence composition.
Default deterministic answers do not use an external LLM.

No GitHub account or hosting service is needed to run locally. Source publication
status is recorded in [PROJECT_STATUS.md](../PROJECT_STATUS.md); publishing a Git
repository does not deploy a running application.

## Upgrading to v0.2

Stop the local processes, back up `runtime/`, update the source, and restart using
the same paths (or the existing named Docker volume). Query assistance changes
only incoming search wording. It introduces no dependency, database migration,
embedding-identity change or model download. Existing vectors and logged records
remain usable. Docker users rebuild while connected, then reuse their volume;
do not run `docker compose down -v` against data you want to retain.

The copilot provides a wording-assistance checkbox; API clients can pass
`query_assistance: false` to `/search` or `/ask`. Direct ID lookup respects filters.
Responses retain existing fields and add match explanations and cause groups.
Reproduce the new targeted regression with `python -m evaluation.query_assistance`.

## Verified backup and recovery (v0.3)

Use Python's SQLite backup API to capture a consistent snapshot, including committed
WAL data. The backend can remain running while a snapshot is made:

```bash
python -m scripts.backup create --output backups/maintenance-2026-12-16.db
python -m scripts.backup verify backups/maintenance-2026-12-16.db
python -m scripts.backup restore backups/maintenance-2026-12-16.db --output runtime/recovered.db
```

Choose a new filename each time. Create and restore refuse existing destinations,
including the active database. Validation checks SQLite integrity, every incident,
searchable metadata and embedding identity/dimensions before publishing a snapshot.
The create/restore command prints the snapshot SHA-256 and record count. Backups
contain incident data and vectors, not API keys, configuration or MiniLM weights.
They are not encrypted; protect their location and keep a separate secure copy.
Restore only snapshots from a trusted source; validation does not authenticate their origin.
Snapshot files use owner-only permissions on the tested Linux filesystem.

To recover: stop the backend and dashboard, retain the old database, set
`SQLITE_PATH=runtime/recovered.db` in the local `.env`, and restart normally. Keep
the same embedding provider/model configuration. Check System Health, retrieve a
known incident ID and search a familiar symptom before resuming work. The embedding
cache can be rebuilt; prepared MiniLM weights must be retained separately. A different
embedding identity remains blocked at startup. Do not replace a live SQLite file.

For Docker, run the same commands inside the backend container:

```bash
docker compose exec -T backend python -m scripts.backup create --output runtime/maintenance-backup.db
docker compose exec -T backend python -m scripts.backup verify runtime/maintenance-backup.db
docker compose cp backend:/app/runtime/maintenance-backup.db ./maintenance-backup.db
```

To restore a saved host copy, use `docker compose cp` to copy it into the backend's
`/app/runtime/` directory, then run `scripts.backup restore` with a new output path
there. Stop the application before changing Compose's backend `SQLITE_PATH` to that
restored file, then recreate the services with the same named volume. Compose sets
`SQLITE_PATH` explicitly, so editing `.env` alone does not override that setting.
A backup kept only in the same Docker volume does not protect against volume loss.

Recovery acceptance starts a new backend process against the restored database
and checks the logged incident and evidence lookup. Container acceptance separately
checks backup, restoration and validation inside Docker. Windows/macOS recovery
and filesystem-specific behavior still require testing on the target machine.

## v0.4 import and workload checks

Existing SQLite stores need no reindexing or schema migration. The model identity,
local runtime defaults and provider restrictions are unchanged. Follow the
[import guide](IMPORTING.md) to preview and commit CSV/JSON records, and retain a
verified snapshot before a large import. For disconnected operation, import reads
local files and uses the already-configured local embedding provider.

Reproduce bounded service-level load checks with `python -m scripts.verify_capacity`.
See [measured capacity and its limits](CAPACITY.md); do not treat this short synthetic
check as factory workload qualification. Docker retains the same persistent volume.

## Windows single executable

The owner reported a Smart App Control block for the unsigned preview. Functional
tests are separate from Windows trust. Read the [code signing policy](WINDOWS_TRUST.md)
for the unresolved limitation, signature audit and free source-install option.

See [Windows executable instructions](WINDOWS_EXE.md) for the build, user-folder
persistence, bundled hash mode, verification and code-signing limitations. This
packaging path does not alter the source/Docker database paths or providers.

[Windows preview 2](https://github.com/Gokul-Vinayagam/factory-intelligence-ai/releases/tag/v0.4.0-windows.2)
contains the verified single executable, SHA-256 checksum and machine-readable results.
Actual packaged acceptance passed on Windows Server 2022 x64: all six pages,
logging/import, offline search/answers, backup and restart with 502 records retained.
It is unsigned; physical Windows 10/11 and ARM64 remain unverified.

## Full-history reporting

No database migration or re-embedding is required for the reporting update. Restart
backend and dashboard from the same checkout. SQLite `/analytics` returns exact
aggregate totals and chart groups for the full database, optionally filtered by
`machine`. `/incidents` supports literal `q`, validated `sort`, pagination and exact
`total`/`total_exact` metadata; page size remains bounded to 1,000 at the API and
100 in the dashboard. Export downloads only the current view, not a full backup.
The optional Astra adapter retains its prior bounded behavior and is labeled as such.

## Disposable HTTP and recovery check

With development dependencies installed, run
`python -m scripts.verify_http_workload --seconds 300 --records 2500` to exercise
real localhost requests, snapshot during writes, abrupt process restart and restore.
It uses a temporary database, a random loopback port and a disposable test write key;
existing application data/configuration is untouched. See [methodology and limits](HTTP_WORKLOAD.md).
