"""Timed, closed-loop synthetic HTTP/recovery check; not a factory capacity guarantee."""

import argparse
import json
import math
import os
import platform
import socket
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from backend.services.container import Service
from core.config import ROOT, Settings
from database.backup import copy_snapshot
from scripts.validate_data import load_dataset
from scripts.verify_offline import GUARD


def latency_summary(values):
    values = sorted(values)
    return {
        "requests": len(values),
        "p50_ms": round(values[math.ceil(len(values) * 0.50) - 1], 2),
        "p95_ms": round(values[math.ceil(len(values) * 0.95) - 1], 2),
        "max_ms": round(values[-1], 2),
    }


def check_response(response, expected):
    if response.status_code != expected:
        raise AssertionError(f"Expected HTTP {expected}, received {response.status_code}")
    return response.json()


def measure(seconds, workers, size):
    with tempfile.TemporaryDirectory(prefix="factory-http-check-") as temporary:
        folder = Path(temporary)
        egress = folder / "network-attempts.log"
        os.environ["FACTORY_EGRESS_LOG"] = str(egress)
        exec(compile(GUARD, "<offline-audit>", "exec"), {})
        guard = folder / "guard"
        guard.mkdir()
        (guard / "sitecustomize.py").write_text(GUARD)
        settings = Settings(
            _env_file=None,
            offline_mode=True,
            database_provider="sqlite",
            embedding_provider="hash",
            embedding_dimension=384,
            similarity_threshold=0.32,
            llm_provider="deterministic",
            sqlite_path=folder / "incidents.db",
            embedding_cache=folder / "vectors.db",
        )
        service = Service(settings)
        templates = load_dataset()
        vectors = service.embedder.encode([r.search_text() for r in templates])
        rows = [
            templates[n % len(templates)].model_copy(
                update={
                    "incident_id": f"BASE-{n:06d}",
                    "machine_model": f"HTTP-FIXTURE-{n}",
                    "embedding": vectors[n % len(templates)],
                    "embedding_model": service.embedder.identity,
                }
            )
            for n in range(size)
        ]
        service.repository.insert_many(rows)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        base_url = f"http://127.0.0.1:{port}"
        key = "disposable-http-test-key"
        env = dict(
            os.environ,
            OFFLINE_MODE="true",
            DATABASE_PROVIDER="sqlite",
            EMBEDDING_PROVIDER="hash",
            EMBEDDING_DIMENSION="384",
            LLM_PROVIDER="deterministic",
            SIMILARITY_THRESHOLD="0.32",
            API_WRITE_KEY=key,
            EMBEDDING_CACHE=str(settings.embedding_cache),
            PYTHONUTF8="1",
            PYTHONPATH=str(guard) + os.pathsep + str(ROOT),
        )
        processes = []
        with (folder / "server.log").open("w", encoding="utf-8") as log:

            def stop(process):
                if process.poll() is None:
                    process.kill()  # Deliberately abrupt: exercise committed WAL durability.
                    process.wait(timeout=15)

            def start(database):
                process = subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "uvicorn",
                        "backend.api.main:app",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        str(port),
                        "--no-access-log",
                    ],
                    cwd=ROOT,
                    env={**env, "SQLITE_PATH": str(database)},
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
                processes.append(process)
                for _ in range(300):
                    if process.poll() is not None:
                        raise RuntimeError("Backend exited before readiness")
                    try:
                        with httpx.Client(base_url=base_url, trust_env=False, timeout=2) as client:
                            check_response(client.get("/health"), 200)
                        return process
                    except httpx.HTTPError:
                        time.sleep(0.1)
                raise RuntimeError("Backend readiness timeout")

            samples, errors, inserted = [], [], []
            operation_names = [
                "health",
                "answer",
                "no_match",
                "analytics",
                "browse",
                "insert",
                "duplicate_409",
                "invalid_422",
                "unauthorized_401",
            ]
            try:
                process = start(settings.sqlite_path)
                started = time.perf_counter()
                deadline = started + seconds

                def worker(index):
                    timings, failures, writes = [], [], []
                    last_record = None
                    sequence = 0
                    with httpx.Client(
                        base_url=base_url, trust_env=False, timeout=40, headers={"X-API-Key": key}
                    ) as client:
                        while time.perf_counter() < deadline:
                            kind = sequence % len(operation_names)
                            began = time.perf_counter()
                            try:
                                if kind == 0:
                                    check_response(client.get("/health"), 200)
                                elif kind in (1, 2):
                                    query = (
                                        "CNC spindle bearing vibration"
                                        if kind == 1
                                        else "Explain medieval poetry"
                                    )
                                    data = check_response(
                                        client.post("/ask", json={"query": query}), 200
                                    )
                                    assert data["matched"] == (kind == 1)
                                    assert data["answer_provider"] == "deterministic"
                                    if kind == 1:
                                        assert data["citations"]
                                elif kind == 3:
                                    data = check_response(client.get("/analytics"), 200)
                                    assert data["count"] >= size and data["count_exact"]
                                    assert (
                                        sum(r["incidents"] for r in data["machines"])
                                        == data["count"]
                                    )
                                elif kind == 4:
                                    data = check_response(
                                        client.get("/incidents", params={"q": "BASE-000000"}), 200
                                    )
                                    assert (
                                        data["total"] == 1
                                        and data["incidents"][0]["incident_id"] == "BASE-000000"
                                    )
                                elif kind == 5:
                                    last_record = templates[0].model_dump(
                                        mode="json",
                                        exclude={"embedding", "embedding_model", "created_at"},
                                    )
                                    last_record.update(
                                        incident_id=f"SOAK-{index}-{sequence}",
                                        machine_model=f"SOAK-FIXTURE-{index}-{sequence}",
                                    )
                                    saved = check_response(
                                        client.post("/incidents", json=last_record), 201
                                    )
                                    assert saved["incident_id"] == last_record["incident_id"]
                                    writes.append(saved["incident_id"])
                                elif kind == 6:
                                    check_response(client.post("/incidents", json=last_record), 409)
                                elif kind == 7:
                                    check_response(
                                        client.post(
                                            "/incidents", json={**last_record, "downtime_hours": -1}
                                        ),
                                        422,
                                    )
                                else:
                                    check_response(
                                        client.post(
                                            "/incidents",
                                            json=last_record,
                                            headers={"X-API-Key": ""},
                                        ),
                                        401,
                                    )
                                timings.append(
                                    (operation_names[kind], (time.perf_counter() - began) * 1000)
                                )
                            except Exception as exc:
                                failures.append(
                                    {"operation": operation_names[kind], "type": type(exc).__name__}
                                )
                            sequence += 1
                            time.sleep(0.1)  # Closed-loop pacing, not a maximum-throughput test.
                    return timings, failures, writes

                with ThreadPoolExecutor(max_workers=workers) as pool:
                    futures = [pool.submit(worker, index) for index in range(workers)]
                    next_progress = started + 30
                    snapshot = None
                    while not all(f.done() for f in futures):
                        now = time.perf_counter()
                        if snapshot is None and now - started >= seconds / 2:
                            backup_started = time.perf_counter()
                            snapshot = copy_snapshot(
                                settings.sqlite_path, folder / "live-backup.db"
                            )
                            backup_seconds = time.perf_counter() - backup_started
                        if now >= next_progress:
                            print(f"HTTP workload running: {now - started:.0f}s", flush=True)
                            next_progress = now + 30
                        time.sleep(0.2)
                    for future in futures:
                        timings, failures, writes = future.result()
                        samples.extend(timings)
                        errors.extend(failures)
                        inserted.extend(writes)
                elapsed = time.perf_counter() - started
                assert snapshot is not None
                stop(process)
                restart_started = time.perf_counter()
                process = start(settings.sqlite_path)
                with httpx.Client(base_url=base_url, trust_env=False, timeout=40) as client:
                    count = check_response(client.get("/health"), 200)["database"]["count"]
                    assert count == size + len(inserted)
                    actual = []
                    for offset in range(0, len(inserted), 1000):
                        data = check_response(
                            client.get(
                                "/incidents", params={"q": "SOAK-", "limit": 1000, "offset": offset}
                            ),
                            200,
                        )
                        actual.extend(r["incident_id"] for r in data["incidents"])
                    assert set(actual) == set(inserted)
                restart_seconds = time.perf_counter() - restart_started
                stop(process)
                restore_started = time.perf_counter()
                recovered = folder / "restored.db"
                restored = copy_snapshot(folder / "live-backup.db", recovered)
                process = start(recovered)
                with httpx.Client(base_url=base_url, trust_env=False, timeout=40) as client:
                    restored_count = check_response(client.get("/health"), 200)["database"]["count"]
                    assert restored_count == snapshot["records"] == restored["records"]
                    assert (
                        check_response(client.get("/incidents/BASE-000000"), 200)["incident_id"]
                        == "BASE-000000"
                    )
                restore_seconds = time.perf_counter() - restore_started
                attempts = egress.read_text().splitlines() if egress.exists() else []
                by_kind = defaultdict(list)
                for kind, ms in samples:
                    by_kind[kind].append(ms)
                return {
                    "passed": not errors and not attempts and set(by_kind) == set(operation_names),
                    "scope": "Timed closed-loop synthetic HTTP workload with 0.1s worker pacing; not a maximum-throughput, multi-user or factory SLO qualification",
                    "python": platform.python_version(),
                    "platform": platform.platform(),
                    "initial_records": size,
                    "workers": workers,
                    "requested_seconds": seconds,
                    "elapsed_seconds": round(elapsed, 3),
                    "successful_requests": len(samples),
                    "unexpected_errors": errors,
                    "latency_by_operation": {k: latency_summary(v) for k, v in by_kind.items()},
                    "inserted": len(inserted),
                    "persisted_after_abrupt_restart": count,
                    "all_inserted_ids_retained": True,
                    "restart_check_seconds": round(restart_seconds, 3),
                    "live_backup_records": snapshot["records"],
                    "live_backup_seconds": round(backup_seconds, 3),
                    "restored_records": restored_count,
                    "restore_and_start_seconds": round(restore_seconds, 3),
                    "external_network_attempts": attempts,
                }
            finally:
                for process in processes:
                    stop(process)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=2)
    parser.add_argument("--records", type=int, choices=[500, 2500], default=500)
    parser.add_argument("--output", type=Path, default=ROOT / "tests/results/http-workload.json")
    args = parser.parse_args()
    if not 10 <= args.seconds <= 1800:
        parser.error("Use 10 to 1800 seconds")
    result = measure(args.seconds, args.workers, args.records)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
