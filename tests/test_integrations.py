from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from streamlit.testing.v1 import AppTest

from backend.api.main import app, get_service
from backend.schemas.models import Filters, SearchRequest
from core.config import ROOT
from database.astra_client import AstraRepository, collection_definition
from database.repositories import DuplicateIncident
from rag.llm import OpenAICompatibleSelector


@pytest.fixture
def client(service):
    app.dependency_overrides[get_service] = lambda: service
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client
    app.dependency_overrides.clear()


def test_api_reads(client):
    assert client.get("/health/live").status_code == 200
    assert client.get("/health").json()["database"]["count"] == 100
    rows = client.get("/incidents", params={"machine": "Press", "limit": 2}).json()["incidents"]
    assert len(rows) == 2 and all(r["machine"] == "Press" for r in rows)
    assert "embedding" not in client.get("/incidents/SYN-0001").json()
    assert client.get("/incidents/missing").status_code == 404


def test_api_ask_search(client):
    body = {"query": "CNC spindle vibration bearing wear", "filters": {"machine": "CNC"}}
    answer = client.post("/ask", json=body).json()
    assert answer["matched"] and answer["citations"]
    assert "embedding" not in answer["historical_incidents"][0]["incident"]
    assert client.post("/search", json=body).json()["hits"]


@pytest.mark.parametrize(
    "params",
    [
        {"machine": "invalid"},
        {"min_downtime": 10, "max_downtime": 1},
        {"limit": 1001},
        {"offset": -1},
    ],
)
def test_api_invalid_filters(client, params):
    assert client.get("/incidents", params=params).status_code == 422


def test_api_insert_auth_validation(client, service):
    row = client.get("/incidents/SYN-0001").json()
    for key in ["embedding_model", "created_at"]:
        row.pop(key)
    assert client.post("/incidents", json=row).status_code == 409
    row.update(incident_id="USR-NEW", symptom="Spindle vibration on newly installed fixture")
    assert client.post("/incidents", json=row).status_code == 201
    assert client.get("/incidents/USR-NEW").status_code == 200
    service.settings.api_write_key = SecretStr("local-test-secret")
    assert client.post("/incidents", json=row).status_code == 401
    assert client.post("/incidents", json=row, headers={"X-API-Key": "wrong"}).status_code == 401
    assert (
        client.post("/incidents", json=row, headers={"X-API-Key": "local-test-secret"}).status_code
        == 409
    )
    row["downtime_hours"] = -1
    assert client.post("/incidents", json=row).status_code == 422


def test_redacted_error(client, service, monkeypatch):
    def failed():
        raise RuntimeError("private-token-must-not-leak")

    monkeypatch.setattr(service.repository, "health", failed)
    response = client.get("/health")
    assert response.status_code == 503 and "private-token" not in response.text


def test_astra_adapter(service):
    definition = collection_definition(384)
    assert definition.vector.dimension == 384
    assert "machine" in definition.indexing["allow"]
    collection = MagicMock()
    collection.find_one.return_value = None
    repo = AstraRepository(None, service.embedder.identity, collection=collection)
    row = service.repository.get("SYN-0001")
    repo.insert(row)
    doc = collection.insert_one.call_args.args[0]
    assert doc["_id"] == row.incident_id and doc["$vector"] == row.embedding
    collection.find.return_value = [doc]
    filters = Filters(
        machine="CNC",
        severity="high",
        min_downtime=0,
        max_downtime=10,
        date_from="2024-01-01",
        date_to="2025-01-01",
    )
    assert repo.search(row.embedding, filters, 5)[0][1] == pytest.approx(1)
    args, kwargs = collection.find.call_args
    assert args[0]["machine"] == "CNC"
    assert args[0]["downtime_hours"] == {"$gte": 0, "$lte": 10}
    assert args[0]["date"] == {"$gte": "2024-01-01", "$lte": "2025-01-01"}
    assert kwargs["sort"] == {"$vector": row.embedding}
    assert repo.health()["connected"]
    assert repo.list(Filters())[0].incident_id == row.incident_id
    collection.find_one.return_value = doc
    assert repo.get(row.incident_id).incident_id == row.incident_id
    with pytest.raises(DuplicateIncident):
        repo.insert(row)
    collection.find.side_effect = RuntimeError("Network failure")
    with pytest.raises(RuntimeError):
        repo.health()


@pytest.mark.parametrize(
    "content",
    [
        '{"citations":["FAKE-123"]}',
        '{"citations":[]}',
        '{"citations":[42]}',
        '{"citations":["SYN-0001"],"repair":"invented"}',
        "not json",
        "[]",
    ],
)
def test_invalid_llm_content(service, settings, content):
    settings.offline_mode = False  # Explicit opt-in; transport remains mocked.
    hits = service.engine.retrieve(SearchRequest(query="CNC spindle vibration bearing wear"))
    response = MagicMock()
    response.json.return_value = {"choices": [{"message": {"content": content}}]}
    with patch("rag.llm.httpx.Client") as client:
        client.return_value.__enter__.return_value.post.return_value = response
        with pytest.raises(ValueError):
            OpenAICompatibleSelector(settings).select("fault", hits)


def test_valid_llm_selection(service, settings):
    settings.offline_mode = False  # Explicit opt-in; transport remains mocked.
    hits = service.engine.retrieve(SearchRequest(query="CNC spindle vibration bearing wear"))
    identifier = hits[0].incident.incident_id
    response = MagicMock()
    response.json.return_value = {
        "choices": [{"message": {"content": '{"citations":["' + identifier + '"]}'}}]
    }
    with patch("rag.llm.httpx.Client") as client:
        client.return_value.__enter__.return_value.post.return_value = response
        assert (
            OpenAICompatibleSelector(settings).select("fault", hits)[0].incident.incident_id
            == identifier
        )


@pytest.mark.parametrize("legacy_snapshot", [False, True])
def test_six_dashboard_pages(service, legacy_snapshot):
    def call(method, path, **kwargs):
        if path == "/analytics":
            if legacy_snapshot:
                return {"available": False, "count_exact": False}
            return {"available": True, **service.repository.summary(Filters())}
        if path == "/incidents":
            return {
                "incidents": [
                    r.model_dump(mode="json", exclude={"embedding"})
                    for r in service.repository.list(Filters())
                ]
            }
        if path == "/health":
            return {"database": service.repository.health(), "embedding_provider": "hash"}
        raise AssertionError(path)

    with patch("app.components.views.call", call):
        ui = AppTest.from_file(ROOT / "streamlit_app.py").run(timeout=30)
        assert not ui.exception
        for name in [
            "AI Breakdown Copilot",
            "Incident Explorer",
            "Log New Incident",
            "Analytics",
            "System Health",
        ]:
            ui.sidebar.radio[0].set_value(name).run(timeout=30)
            assert not ui.exception, name
