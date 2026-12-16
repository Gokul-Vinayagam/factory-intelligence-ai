# Import local maintenance history

Import is available under **Log New Incident → Import existing records**. It uses
only offline SQLite and the configured local embedding model. No records are sent
to an external provider. Existing rows are never updated, removed or overwritten.

1. Back up an existing database before a large import.
2. Download the CSV template, or prepare a UTF-8 JSON array of incident objects.
3. Upload at most **250 records / 2 MiB**. Preview validates fields and detects
   duplicate IDs/content both within the file and against the current store.
4. Review the records and their source labels, check the confirmation box, then
   choose **Import reviewed records**. Preview alone adds no incident records and
   does not generate embeddings.
5. Find an imported ID in the copilot or explorer. Preserve the original source file
   securely; do not commit private maintenance files to GitHub.

The commit uses one SQLite transaction. If any record conflicts, including a record
inserted after preview, the entire batch is rejected. A competing writer's own
record remains intact. Embedding-cache entries may be generated before a rejected
commit; these do not add incident records.

## File format

Required columns/fields:

| Field | Format |
|---|---|
| `incident_id` | Unique ID, 3–64 characters; starts with a letter/digit, followed by letters, digits, underscore or hyphen |
| `machine` | CNC, Conveyor, Press or Compressor |
| `machine_model` | Nonempty model/asset name, up to 120 characters |
| `symptom`, `root_cause` | Documented text, 2–2,000 characters each |
| `fix_steps` | 1–20 historical actions, 2–2,000 characters each |
| `downtime_hours` | Number from 0 to 8,760 |
| `severity` | low, medium, high or critical |
| `date` | YYYY-MM-DD, not in the future |
| `components` | 1–20 nonempty entries, up to 120 characters each |
| `keywords` | 1–30 nonempty entries, up to 120 characters each |
| `synthetic_data` | Explicit `true` or `false`; never inferred |

CSV list fields use `|` between entries. JSON uses arrays, and `synthetic_data`
must be an actual JSON boolean. Use JSON for text containing literal `|` characters.
Unexpected columns, missing fields and duplicate CSV headers are rejected. Do not
include embeddings, `embedding_model` or `created_at`; the app supplies them.
The explorer's CSV export is a readable export, not this import schema.

Mark only actual, authorized observations as `synthetic_data=false`. That label
means user-supplied, **not independently validated**. The downloadable example
remains marked synthetic. No real factory records are bundled with this release.

## CLI and API

Run from the repository root in the activated environment:

```bash
python -m scripts.import_incidents maintenance.csv
python -m scripts.import_incidents maintenance.csv --commit
```

The first command previews. `--commit` explicitly inserts a validated batch. A
conflict or invalid file exits nonzero. Both use the configured local SQLite path.
For a fresh real-data store, use a new `SQLITE_PATH` and import before the first
backend startup; this avoids seeding demo records into that store. Keep existing
stores and backups intact. Do not change embedding identity over existing vectors.

`POST /incidents/import` accepts `{"incidents": [...], "dry_run": true}` (preview
is the default). Set `dry_run` to false to commit; the existing optional `X-API-Key`
is enforced for commit. The API limits batches to 250 validated records. File size
limits apply to the dashboard/CLI parser. A successful preview is not a reservation;
commit checks duplicates again. This is a local single-user workflow, not a shared
multi-user ingestion service.
