"""Bounded synthetic service-level workload; not a production or HTTP capacity claim."""

import argparse
import json
import math
import platform
import socket
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from backend.schemas.models import Incident, SearchRequest
from backend.services.container import Service
from core.config import ROOT, Settings
from database.repositories import SQLiteRepository
from embeddings.providers import cosine
from scripts.validate_data import load_dataset

QUESTIONS = ["CNC spindle bearing vibration", "conveyer belt slipping", "Explain medieval poetry"]


def measure(size, requests, workers):
    with tempfile.TemporaryDirectory() as temporary:
        settings = Settings(
            _env_file=None,
            offline_mode=True,
            database_provider="sqlite",
            embedding_provider="hash",
            llm_provider="deterministic",
            sqlite_path=Path(temporary) / "incidents.db",
            embedding_cache=Path(temporary) / "vectors.db",
        )
        service = Service(settings)
        templates = load_dataset()
        vectors = service.embedder.encode([row.search_text() for row in templates])
        rows = [
            templates[n % len(templates)].model_copy(
                update={
                    "incident_id": f"LOAD-{n:06d}",
                    "machine_model": f"LOAD-FIXTURE-{n:06d}",
                    "embedding": vectors[n % len(templates)],
                    "embedding_model": service.embedder.identity,
                }
            )
            for n in range(size)
        ]
        service.repository.insert_many(rows)
        for query in QUESTIONS:
            service.engine.answer(SearchRequest(query=query))

        def operation(n):
            start = perf_counter()
            if n % 6 == 5:
                record = rows[0].model_copy(
                    update={"incident_id": f"LOAD-WRITE-{n}", "machine_model": f"LOAD-WRITER-{n}"}
                )
                service.repository.insert(record)
                kind = "insert"
            else:
                query = QUESTIONS[n % len(QUESTIONS)]
                answer = service.engine.answer(SearchRequest(query=query))
                assert answer.matched == (n % len(QUESTIONS) != 2)
                kind = "answer"
            return kind, (perf_counter() - start) * 1000

        started = perf_counter()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            timings = list(pool.map(operation, range(requests)))
        elapsed = perf_counter() - started
        inserted = sum(kind == "insert" for kind, _ in timings)
        restarted = Service(settings)
        assert restarted.repository.health()["count"] == size + inserted
        assert all(
            restarted.repository.get(f"LOAD-WRITE-{n}") for n in range(requests) if n % 6 == 5
        )
        result = {
            "initial_records": size,
            "operations": requests,
            "workers": workers,
            "elapsed_seconds": round(elapsed, 3),
            "operations_per_second": round(requests / elapsed, 2),
            "inserted": inserted,
            "persisted_after_restart": size + inserted,
            "errors": 0,
        }
        for kind in ("answer", "insert"):
            values = sorted(ms for operation_kind, ms in timings if operation_kind == kind)
            if values:
                result[kind + "_p50_ms"] = round(values[math.ceil(len(values) * 0.5) - 1], 2)
                result[kind + "_p95_ms"] = round(values[math.ceil(len(values) * 0.95) - 1], 2)
        return result


def scalar_reference(self, vector, filters, limit):
    clause, values = self.clause(filters)
    with self.connect() as db:
        rows = db.execute("SELECT payload FROM incidents" + clause, values).fetchall()
    incidents = [Incident.model_validate_json(row[0]) for row in rows]
    return sorted(
        [(i, cosine(vector, i.embedding)) for i in incidents],
        key=lambda item: (-item[1], item[0].incident_id),
    )[:limit]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sizes", type=int, nargs="+", choices=[500, 2500, 5000], default=[500, 2500]
    )
    parser.add_argument("--requests", type=int, default=24)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--output", type=Path, default=ROOT / "tests/results/capacity.json")
    parser.add_argument(
        "--scalar-reference",
        action="store_true",
        help="Measure the prior per-record cosine implementation for comparison",
    )
    args = parser.parse_args()
    if not 6 <= args.requests <= 200 or not 1 <= args.workers <= 8:
        parser.error("Use 6–200 operations and 1–8 workers")

    def blocked(*_args, **_kwargs):
        raise AssertionError("Capacity verification does not permit networking")

    socket.socket.connect = blocked
    socket.socket.connect_ex = blocked
    socket.getaddrinfo = blocked
    comparison = (
        patch.object(SQLiteRepository, "search", scalar_reference)
        if args.scalar_reference
        else nullcontext()
    )
    with comparison:
        results = [measure(n, args.requests, args.workers) for n in args.sizes]
    report = {
        "scoring": "scalar reference" if args.scalar_reference else "batched NumPy cosine",
        "scope": "Synthetic service-level concurrent reads/writes; warm query cache; no HTTP/browser load; not a sustained or real-data production qualification",
        "python": platform.python_version(),
        "platform": platform.platform(),
        "dataset": "Replicas of bundled synthetic records in temporary stores; original dataset unchanged",
        "networking": "Socket connect/connect_ex and DNS blocked",
        "results": results,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
