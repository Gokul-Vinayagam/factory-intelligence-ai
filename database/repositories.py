from __future__ import annotations

import sqlite3
from contextlib import closing
from typing import Protocol

import numpy as np

from backend.schemas.models import Filters, Incident


class DuplicateIncident(ValueError):
    pass


class Repository(Protocol):
    def insert(self, incident: Incident) -> None: ...
    def get(self, incident_id: str) -> Incident | None: ...
    def list(self, filters: Filters, limit: int = 1000, offset: int = 0) -> list[Incident]: ...
    def search(
        self, vector: list[float], filters: Filters, limit: int
    ) -> list[tuple[Incident, float]]: ...
    def health(self) -> dict: ...


class SQLiteRepository:
    def __init__(self, path, identity):
        self.path, self.identity = path, identity
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT)")
            db.execute(
                "INSERT OR IGNORE INTO metadata VALUES ('embedding_identity',?)", (identity,)
            )
            if (
                db.execute("SELECT value FROM metadata WHERE key='embedding_identity'").fetchone()[
                    0
                ]
                != identity
            ):
                raise ValueError("Embedding provider changed: use a new store")
            db.execute(
                "CREATE TABLE IF NOT EXISTS incidents (id TEXT PRIMARY KEY, fingerprint TEXT UNIQUE, machine TEXT, severity TEXT, date TEXT, downtime REAL, payload TEXT NOT NULL)"
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS incident_filters ON incidents(machine,severity,date,downtime)"
            )

    def connect(self):
        return sqlite3.connect(self.path, timeout=30)

    def insert(self, i):
        self.insert_many([i])

    def insert_many(self, incidents):
        rows = list(incidents)
        if any(i.embedding_model != self.identity for i in rows):
            raise ValueError("Embedding identity mismatch")
        try:
            with closing(self.connect()) as db, db:
                db.executemany(
                    "INSERT INTO incidents VALUES (?,?,?,?,?,?,?)",
                    [
                        (
                            i.incident_id,
                            i.fingerprint(),
                            i.machine,
                            i.severity,
                            i.date.isoformat(),
                            i.downtime_hours,
                            i.model_dump_json(),
                        )
                        for i in rows
                    ],
                )
        except sqlite3.IntegrityError as exc:
            raise DuplicateIncident("Incident ID or exact incident content already exists") from exc

    def import_conflicts(self, incidents):
        # Bound at the service/API boundary: at most 250 records / 500 SQL parameters.
        ids = [i.incident_id for i in incidents]
        fingerprints = [i.fingerprint() for i in incidents]
        slots = ",".join("?" for _ in ids)
        with closing(self.connect()) as db:
            existing = db.execute(
                f"SELECT id,fingerprint FROM incidents WHERE id IN ({slots}) OR fingerprint IN ({slots})",
                [*ids, *fingerprints],
            ).fetchall()
        seen_ids = {row[0] for row in existing}
        seen_fingerprints = {row[1] for row in existing}
        conflicts = []
        for incident in incidents:
            if incident.incident_id in seen_ids or incident.fingerprint() in seen_fingerprints:
                conflicts.append(incident.incident_id)
            seen_ids.add(incident.incident_id)
            seen_fingerprints.add(incident.fingerprint())
        return conflicts

    def get(self, incident_id):
        with closing(self.connect()) as db:
            row = db.execute("SELECT payload FROM incidents WHERE id=?", (incident_id,)).fetchone()
        return Incident.model_validate_json(row[0]) if row else None

    @staticmethod
    def clause(f):
        clauses, values = [], []
        for col, op, value in [
            ("machine", "=", f.machine),
            ("severity", "=", f.severity),
            ("downtime", ">=", f.min_downtime),
            ("downtime", "<=", f.max_downtime),
            ("date", ">=", f.date_from),
            ("date", "<=", f.date_to),
        ]:
            if value is not None:
                clauses.append(f"{col} {op} ?")
                values.append(value.isoformat() if hasattr(value, "isoformat") else value)
        return (" WHERE " + " AND ".join(clauses) if clauses else ""), values

    def list(self, filters, limit=1000, offset=0):
        clause, values = self.clause(filters)
        with closing(self.connect()) as db:
            rows = db.execute(
                "SELECT payload FROM incidents"
                + clause
                + " ORDER BY date DESC,id LIMIT ? OFFSET ?",
                [*values, limit, offset],
            ).fetchall()
        return [Incident.model_validate_json(r[0]) for r in rows]

    def search(self, vector, filters, limit):
        clause, values = self.clause(filters)
        with closing(self.connect()) as db:
            rows = db.execute("SELECT payload FROM incidents" + clause, values).fetchall()
        incidents = [Incident.model_validate_json(r[0]) for r in rows]
        if not incidents:
            return []
        matrix = np.asarray([i.embedding for i in incidents], dtype=float)
        query = np.asarray(vector, dtype=float)
        denominator = np.sqrt(np.einsum("ij,ij->i", matrix, matrix)) * np.linalg.norm(query)
        scores = np.divide(
            np.einsum("ij,j->i", matrix, query),
            denominator,
            out=np.zeros(len(incidents)),
            where=denominator != 0,
        )
        scores = np.clip(scores, -1, 1)
        # Stabilize floating-point ties; stored vectors and model identity stay unchanged.
        return sorted(
            [(i, float(score)) for i, score in zip(incidents, scores, strict=True)],
            key=lambda item: (-round(item[1], 12), item[0].incident_id),
        )[:limit]

    def page(self, filters, limit=100, offset=0, query="", sort="date"):
        ordering = {
            "date": "date DESC,id",
            "downtime_hours": "downtime DESC,id",
            "machine": "machine,id",
            "incident_id": "id",
        }[sort]
        clause, values = self.clause(filters)
        if query:
            clause += " AND " if clause else " WHERE "
            clause += "instr(casefold(id || ' ' || json_extract(payload,'$.symptom') || ' ' || json_extract(payload,'$.root_cause') || ' ' || json_extract(payload,'$.components')),?) > 0"
            values.append(query.casefold())
        with closing(self.connect()) as db:
            db.create_function("casefold", 1, str.casefold, deterministic=True)
            db.execute("BEGIN")  # Count and page describe the same read snapshot.
            total = db.execute("SELECT COUNT(*) FROM incidents" + clause, values).fetchone()[0]
            rows = db.execute(
                "SELECT payload FROM incidents"
                + clause
                + " ORDER BY "
                + ordering
                + " LIMIT ? OFFSET ?",
                [*values, limit, offset],
            ).fetchall()
        return [Incident.model_validate_json(row[0]) for row in rows], total

    def summary(self, filters):
        clause, values = self.clause(filters)
        with closing(self.connect()) as db:
            db.row_factory = sqlite3.Row
            db.execute("BEGIN")

            def query(columns, suffix=""):
                return [
                    dict(row)
                    for row in db.execute(
                        "SELECT " + columns + " FROM incidents" + clause + suffix, values
                    )
                ]

            totals = query(
                "COUNT(*) AS count, COUNT(DISTINCT machine) AS machine_types, COALESCE(AVG(downtime),0) AS average_downtime, COALESCE(SUM(severity IN ('high','critical')),0) AS high_critical, COALESCE(SUM(json_extract(payload,'$.synthetic_data')=1),0) AS synthetic, COUNT(DISTINCT json_extract(payload,'$.root_cause')) AS cause_count"
            )[0]
            return {
                **totals,
                "count_exact": True,
                "machines": query(
                    "machine, COUNT(*) AS incidents, SUM(downtime) AS downtime_hours",
                    " GROUP BY machine ORDER BY machine",
                ),
                "severities": query(
                    "severity, COUNT(*) AS incidents, AVG(downtime) AS downtime_hours",
                    " GROUP BY severity ORDER BY severity",
                ),
                "trend": query(
                    "substr(date,1,7) AS month, SUM(downtime) AS downtime_hours",
                    " GROUP BY month ORDER BY month",
                ),
                "causes": query(
                    "json_extract(payload,'$.root_cause') AS root_cause, COUNT(*) AS incidents, AVG(downtime) AS average_downtime",
                    " GROUP BY root_cause ORDER BY incidents DESC,root_cause LIMIT 20",
                ),
            }

    def health(self):
        with closing(self.connect()) as db:
            count = db.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
        return {"provider": "sqlite", "connected": True, "count": count, "count_exact": True}
