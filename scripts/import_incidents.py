"""Validate/preview local incident imports; --commit explicitly writes the whole batch."""

import argparse
import json
from pathlib import Path

from backend.services.container import Service
from core.config import Settings
from ingestion.files import MAX_BYTES, parse_import


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument(
        "--commit", action="store_true", help="Insert the entire validated batch atomically"
    )
    args = parser.parse_args()
    try:
        with args.source.open("rb") as stream:
            request = parse_import(stream.read(MAX_BYTES + 1), args.source.suffix)
        settings = Settings()
        if not settings.offline_mode or settings.database_provider != "sqlite":
            raise ValueError("Imports require offline SQLite mode")
        result = Service(settings).import_incidents(
            request.model_copy(update={"dry_run": not args.commit})
        )
        print(json.dumps(result, indent=2))
        if not result["ready"]:
            raise SystemExit(1)
    except (ValueError, OSError):
        parser.exit(
            1,
            "Import failed. Check the file format, provenance, required fields, duplicate records and offline configuration. No incident batch was committed.\n",
        )


if __name__ == "__main__":
    main()
