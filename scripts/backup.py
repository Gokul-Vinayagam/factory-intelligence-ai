"""Create, verify or restore a local SQLite snapshot without overwriting data."""

import argparse
import json
import sqlite3
from pathlib import Path

from core.config import Settings
from database.backup import copy_snapshot, inspect_snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser(
        "create", help="Snapshot the local database, including committed WAL data"
    )
    create.add_argument("--source", type=Path)
    create.add_argument("--output", type=Path, required=True)
    verify = commands.add_parser(
        "verify", help="Check SQLite integrity, records and vector identity"
    )
    verify.add_argument("source", type=Path)
    restore = commands.add_parser(
        "restore", help="Restore to a NEW database path; never replace the active store"
    )
    restore.add_argument("source", type=Path)
    restore.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "verify":
            report = inspect_snapshot(args.source)
        else:
            source = args.source
            if source is None:
                settings = Settings()
                if settings.database_provider != "sqlite":
                    raise ValueError("This backup command supports SQLite only")
                source = settings.sqlite_path
            report = copy_snapshot(source, args.output)
        print(json.dumps({"operation": args.command, "verified": True, **report}, indent=2))
    except (OSError, ValueError, sqlite3.Error):
        parser.exit(
            1,
            "Backup/recovery failed. Check the source, integrity, permissions and that the destination is new. Existing files were not overwritten.\n",
        )


if __name__ == "__main__":
    main()
