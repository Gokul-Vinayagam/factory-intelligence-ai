"""Validated SQLite snapshots. Existing destinations are never overwritten."""

import hashlib
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from backend.schemas.models import Incident


def inspect_snapshot(path):
    path = Path(path).resolve(strict=True)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            raise ValueError("SQLite integrity check failed")
        row = db.execute("SELECT value FROM metadata WHERE key='embedding_identity'").fetchone()
        if not row or not row[0]:
            raise ValueError("Missing embedding identity")
        identity = row[0]
        try:
            dimension = int(identity.split(":")[2])
        except (ValueError, IndexError) as exc:
            raise ValueError("Invalid embedding identity") from exc
        if not 32 <= dimension <= 4096:
            raise ValueError("Invalid embedding dimension")
        count = 0
        for key, fingerprint, machine, severity, observed, downtime, payload in db.execute(
            "SELECT id,fingerprint,machine,severity,date,downtime,payload FROM incidents"
        ):
            incident = Incident.model_validate_json(payload)
            if incident.embedding_model != identity or not incident.embedding:
                raise ValueError("Incident embedding identity or vector is invalid")
            if len(incident.embedding) != dimension:
                raise ValueError("Inconsistent embedding dimensions")
            if (key, fingerprint, machine, severity, observed, downtime) != (
                incident.incident_id,
                incident.fingerprint(),
                incident.machine,
                incident.severity,
                incident.date.isoformat(),
                incident.downtime_hours,
            ):
                raise ValueError("Incident payload and searchable metadata disagree")
            count += 1
    return {"records": count, "embedding_identity": identity, "vector_dimension": dimension}


def copy_snapshot(source, destination):
    """Capture committed WAL data, validate, then publish atomically without clobbering."""
    source, destination = Path(source).resolve(strict=True), Path(destination).absolute()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Choose a new destination; existing files are never overwritten")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".factory-backup-", dir=destination.parent) as folder:
        temporary = Path(folder) / "snapshot.db"
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as original:
            with closing(sqlite3.connect(temporary)) as snapshot:
                original.backup(snapshot)
                snapshot.execute("PRAGMA journal_mode=DELETE")
        os.chmod(temporary, 0o600)
        report = inspect_snapshot(temporary)
        report["sha256"] = hashlib.sha256(temporary.read_bytes()).hexdigest()
        # A hard link is an atomic, exclusive publication on the same filesystem.
        # Unlike replace(), it cannot overwrite a destination created concurrently.
        os.link(temporary, destination)
    return report
