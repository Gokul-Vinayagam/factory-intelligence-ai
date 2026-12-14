import argparse

from backend.services.container import Service
from core.config import Settings
from database.repositories import DuplicateIncident
from scripts.validate_data import load_dataset


def seed(service):
    rows = load_dataset()
    inserted = skipped = 0
    for start in range(0, len(rows), 50):
        batch = rows[start : start + 50]
        vectors = service.embedder.encode([r.search_text() for r in batch])
        for row, vector in zip(batch, vectors, strict=True):
            row.embedding, row.embedding_model = vector, service.embedder.identity
            try:
                service.repository.insert(row)
                inserted += 1
            except DuplicateIncident:
                skipped += 1
    return {"inserted": inserted, "skipped_duplicates": skipped}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--allow-astra", action="store_true")
    args = parser.parse_args()
    settings = Settings()
    if settings.database_provider == "astra" and not args.allow_astra:
        raise SystemExit("Cloud seed requires explicit --allow-astra")
    print(seed(Service(settings)))
