# Configuration and deployment

## Astra DB

1. Choose an Astra DB Serverless database supporting vector collections. Verify
   your account's current free allocation; no subscription purchase is required by this code.
2. Copy `.env.example` to `.env` and set `DATABASE_PROVIDER=astra`,
   `ASTRA_DB_API_ENDPOINT`, `ASTRA_DB_APPLICATION_TOKEN`, `ASTRA_DB_KEYSPACE` and a
   new `ASTRA_DB_COLLECTION`. Never commit `.env` or a real token.
3. Choose hash or sentence-transformers embeddings before provisioning. MiniLM
   produces 384 dimensions. Keep the supplied pinned revision for the supplied
   model; if changing models, change `EMBEDDING_REVISION` too.
4. Run `python -m scripts.setup_astra`. It creates a cosine vector collection with
   selective metadata indexes. It never drops or overwrites an existing collection.
5. Run `python -m scripts.seed --allow-astra`. This is an explicit cloud write of
   500 synthetic records. Reruns skip known duplicates; embeddings are cached.
6. Start the API, call `/health`, then `/search` with machine and severity filters.
   Record observed results before marking live integration passed.

The adapter was implemented against official AstraPy 2.3+ documentation:

- https://docs.datastax.com/en/astra-api-docs/_attachments/python-client/astrapy/info.html
- https://docs.datastax.com/en/astra-api-docs/_attachments/python-client/astrapy/collection.html

It uses `DataAPIClient.get_database`, `CollectionDefinition.builder()` with
`with_vector_dimension`, `with_vector_metric` and `with_indexing`; query uses
`find(filter, sort={"$vector": vector}, include_similarity=True)`. Raw cosine is
recomputed on returned vectors for a consistent confidence gate. No native hybrid
search is claimed. Provider/model identity separates caches and stored vectors.

## Local storage and security

SQLite uses transactions, WAL, parameterized queries, a unique incident ID and a
unique content fingerprint. It is a small-dataset offline demo store, not a
distributed vector database. Astra uses atomic `_id` uniqueness and a non-atomic
content precheck; serialize ingestion before relying on content uniqueness with
multiple writers. External writers must not mix embedding models in a collection.

Set `API_WRITE_KEY` before exposing writes. A shared key is service authentication,
not per-user authorization. Read routes expose incident data. Before hosting real
records add user authentication, tenant controls, TLS, rate limiting, request-size
limits, audit logs, retention policies and backups. Errors and structured logs omit
exception text so SDK secrets are not accidentally returned. Never connect the
application to machine-control systems or use it to authorize repairs.

## Streamlit Community Cloud

Deploy `streamlit_app.py` from GitHub with Python 3.12. Deploy FastAPI separately
and set a reachable HTTPS `BACKEND_URL` and matching `API_WRITE_KEY` in Streamlit
secrets. Root secrets can be provided as environment variables. The dashboard
does not launch a backend on Community Cloud. A hosted `localhost` URL refers to
the dashboard's own host, not your backend. Use Astra for persistent hosted records;
local cloud disk may be ephemeral. Check current host memory and service limits.

Official instructions:
https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy

## Backend and Docker

Run `uvicorn backend.api.main:app --host 0.0.0.0 --port 8000 --no-access-log` behind
an authenticated HTTPS proxy. `/health/live` checks the process and `/health`
performs a database read. Provision cloud schema explicitly before deployment.
The Compose default image uses hash embeddings and non-root users; no model
download occurs. A semantic image must add CPU PyTorch, the semantic requirements
and a persistent model cache. Do not run multiple replicas against independent SQLite files.

Compose uses an optional `.env` file (requires v2.24+) and a named database volume.
Do not delete the volume if it contains records you need. The supplied workflow
validates Compose and builds the Docker image on a Docker-equipped runner; a
configured workflow is not a successful hosted CI run.

## Optional inference

Set `LLM_PROVIDER=openai-compatible`, `LLM_BASE_URL`, `LLM_MODEL` and any required
`LLM_API_KEY`. A local compatible provider can avoid inference charges. External
providers may bill separately. Queries, selected symptoms and causes are sent to
that provider. The model can select only supplied IDs: free-form repair commands
and numerical estimates are not accepted. Malformed responses fall back safely.

## GitHub

No destination remote was supplied for this project. The archive includes a
`history.bundle` of recovered milestones. To restore history, run
`git clone history.bundle factory-intelligence-ai`. Inspect the intended remote
before adding it and pushing; do not overwrite existing history or force-push.
No repository creation, push or deployment has been performed.
