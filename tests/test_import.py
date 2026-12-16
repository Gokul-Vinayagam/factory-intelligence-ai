import json
import socket
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError

from backend.api.main import app, get_service
from backend.schemas.models import ImportRequest, SearchRequest
from backend.services.container import Service
from database.repositories import DuplicateIncident
from ingestion.files import MAX_BYTES, csv_template, parse_import


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("Import must remain local")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)


def rows(service, count=2):
    original = service.repository.get("SYN-0001").model_dump(
        mode="json", exclude={"embedding", "embedding_model", "created_at"}
    )
    return [
        {
            **original,
            "incident_id": f"IMPORT-{n}",
            "symptom": f"Imported spindle vibration observation {n}",
            "synthetic_data": False,
        }
        for n in range(count)
    ]


def test_preview_no_embeddings_or_records_then_atomic_import_and_restart(service, settings):
    request = ImportRequest(incidents=rows(service))
    with patch.object(
        service.embedder, "encode", side_effect=AssertionError("Preview must not embed")
    ):
        result = service.import_incidents(request)
    assert result["ready"] and result["inserted"] == 0
    assert service.repository.health()["count"] == 100
    assert service.import_incidents(request.model_copy(update={"dry_run": False}))["inserted"] == 2
    restarted = Service(settings)
    assert restarted.repository.health()["count"] == 102
    assert not restarted.repository.get("IMPORT-0").synthetic_data
    assert restarted.engine.answer(SearchRequest(query="IMPORT-0")).citations == ["IMPORT-0"]


@pytest.mark.parametrize(
    "kind", ["within_ids", "within_content", "existing_id", "existing_content"]
)
def test_duplicate_preview_and_commit_leave_database_unchanged(service, kind):
    batch = rows(service)
    if kind == "within_ids":
        batch[1]["incident_id"] = batch[0]["incident_id"]
    if kind == "within_content":
        batch[1]["symptom"] = batch[0]["symptom"]
    if kind == "existing_id":
        batch[1]["incident_id"] = "SYN-0001"
    if kind == "existing_content":
        batch[1]["symptom"] = service.repository.get("SYN-0001").symptom
    request = ImportRequest(incidents=batch)
    assert not service.import_incidents(request)["ready"]
    with pytest.raises(DuplicateIncident):
        service.import_incidents(request.model_copy(update={"dry_run": False}))
    assert service.repository.health()["count"] == 100
    assert service.repository.get("IMPORT-0") is None


def test_transaction_rolls_back_earlier_rows_on_late_duplicate(service):
    original = service.repository.get("SYN-0001")
    fresh = original.model_copy(
        update={"incident_id": "NEW-ATOMIC", "symptom": "Unique atomic transaction test"}
    )
    with pytest.raises(DuplicateIncident):
        service.repository.insert_many([fresh, original])
    assert service.repository.get("NEW-ATOMIC") is None
    assert service.repository.health()["count"] == 100


def test_race_after_preview_is_rejected_without_partial_import(service):
    request = ImportRequest(incidents=rows(service), dry_run=False)
    original = service.repository.insert_many

    def concurrent_insert(records):
        original([records[-1]])
        original(records)

    with patch.object(service.repository, "insert_many", side_effect=concurrent_insert):
        with pytest.raises(DuplicateIncident):
            service.import_incidents(request)
    assert service.repository.get("IMPORT-0") is None
    assert service.repository.get("IMPORT-1") is not None
    assert service.repository.health()["count"] == 101


def test_csv_and_json_parsing_provenance_and_lists(service):
    parsed = parse_import(csv_template().encode(), ".csv")
    assert parsed.dry_run and parsed.incidents[0].synthetic_data
    assert len(parsed.incidents[0].fix_steps) == 2
    assert (
        parse_import(json.dumps(rows(service)).encode(), ".json").incidents[0].synthetic_data
        is False
    )
    missing = rows(service)
    missing[0].pop("synthetic_data")
    with pytest.raises(ValidationError):
        parse_import(json.dumps(missing).encode(), ".json")


@pytest.mark.parametrize(
    "content,suffix",
    [
        (b"{}", ".json"),
        (b"[]", ".json"),
        (b"not json", ".json"),
        (b"a,a\n1,2", ".csv"),
        (b"x\n1,2", ".csv"),
        (b"x,y\n1", ".csv"),
        (b"x\n1", ".csv"),
        (b"bad", ".txt"),
        (b"\xff", ".json"),
        (b'a,b\n"unterminated', ".csv"),
        (b"x\n" + b"a" * 150000, ".csv"),
        (b"[" * 1100 + b"]" * 1100, ".json"),
    ],
)
def test_invalid_import_files(content, suffix):
    with pytest.raises(ValueError):
        parse_import(content, suffix)


def test_import_limits_and_unknown_fields(service):
    with pytest.raises(ValueError):
        parse_import(b" " * (MAX_BYTES + 1), ".json")
    with pytest.raises(ValidationError):
        ImportRequest(incidents=rows(service, 251))
    batch = rows(service)
    batch[0]["unexpected"] = "value"
    with pytest.raises(ValidationError):
        ImportRequest(incidents=batch)
    csv = csv_template().splitlines()
    with pytest.raises(ValueError):
        parse_import((csv[0] + "\n" + "\n".join([csv[1]] * 251)).encode(), ".csv")


def test_external_configuration_rejected_before_embedding(service):
    service.settings.offline_mode = False
    with patch.object(
        service.embedder, "encode", side_effect=AssertionError("No embedding allowed")
    ):
        with pytest.raises(ValueError, match="offline SQLite"):
            service.import_incidents(ImportRequest(incidents=rows(service), dry_run=False))


def test_api_preview_default_auth_commit_and_validation(service):
    app.dependency_overrides[get_service] = lambda: service
    try:
        with TestClient(app) as client:
            payload = {"incidents": rows(service)}
            assert client.post("/incidents/import", json=payload).json()["dry_run"]
            service.settings.api_write_key = SecretStr("test-local-import-key")
            payload["dry_run"] = False
            assert client.post("/incidents/import", json=payload).status_code == 401
            response = client.post(
                "/incidents/import", json=payload, headers={"X-API-Key": "test-local-import-key"}
            )
            assert response.status_code == 200 and response.json()["inserted"] == 2
            assert (
                client.post(
                    "/incidents/import",
                    json=payload,
                    headers={"X-API-Key": "test-local-import-key"},
                ).status_code
                == 409
            )
            payload["incidents"][0]["downtime_hours"] = -1
            assert client.post("/incidents/import", json=payload).status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_import_requires_explicit_boolean_provenance(service):
    batch = rows(service)
    batch[0]["synthetic_data"] = "false"
    with pytest.raises(ValidationError):
        ImportRequest(incidents=batch)


def test_batched_cosine_agrees_with_scalar_oracle_and_empty_filters(service):
    from backend.schemas.models import Filters
    from embeddings.providers import cosine

    filters = Filters(machine="CNC")
    records = service.repository.list(filters)
    for vector in [service.embedder.encode(["CNC spindle vibration bearing"])[0], [0.0] * 384]:
        expected = sorted(
            [(i, cosine(vector, i.embedding)) for i in records],
            key=lambda item: (-round(item[1], 12), item[0].incident_id),
        )[:10]
        actual = service.repository.search(vector, filters, 10)
        assert [i.incident_id for i, _ in actual] == [i.incident_id for i, _ in expected]
        assert [score for _, score in actual] == pytest.approx(
            [score for _, score in expected], abs=1e-12
        )
    assert service.repository.search([0.0] * 384, Filters(min_downtime=8000), 5) == []


def test_import_cli_preview_then_commit(service, settings, tmp_path):
    import os
    import subprocess
    import sys

    from core.config import ROOT

    source = tmp_path / "incidents.json"
    source.write_text(json.dumps(rows(service)))
    env = {
        **os.environ,
        "OFFLINE_MODE": "true",
        "DATABASE_PROVIDER": "sqlite",
        "EMBEDDING_PROVIDER": "hash",
        "LLM_PROVIDER": "deterministic",
        "SQLITE_PATH": str(settings.sqlite_path),
        "EMBEDDING_CACHE": str(settings.embedding_cache),
    }
    command = [sys.executable, "-m", "scripts.import_incidents", str(source)]
    preview = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, check=True)
    assert json.loads(preview.stdout)["inserted"] == 0
    assert service.repository.health()["count"] == 100
    commit = subprocess.run(
        [*command, "--commit"], cwd=ROOT, env=env, capture_output=True, text=True, check=True
    )
    assert json.loads(commit.stdout)["inserted"] == 2
    duplicate = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True)
    assert duplicate.returncode == 1 and service.repository.health()["count"] == 102
