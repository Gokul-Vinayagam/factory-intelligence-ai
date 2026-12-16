"""SQLite context managers commit transactions but do not close file handles."""

import sqlite3

import pytest

from backend.schemas.models import Filters, IncidentInput, SearchRequest
from backend.services.container import Service
from database.repositories import DuplicateIncident, SQLiteRepository
from scripts.generate_data import generate


@pytest.fixture
def connections(monkeypatch):
    opened = []
    connect = sqlite3.connect

    def track(*args, **kwargs):
        connection = connect(*args, **kwargs)
        opened.append(connection)  # Keep references so GC cannot hide leaked handles.
        return connection

    monkeypatch.setattr(sqlite3, "connect", track)
    yield opened
    for connection in opened:
        connection.close()


def assert_closed(connections):
    assert connections
    for connection in connections:
        with pytest.raises(sqlite3.ProgrammingError, match="closed database"):
            connection.execute("SELECT 1")


def test_operations_release_sqlite_handles(settings, connections):
    service = Service(settings)
    row = generate(1)[0]
    data = IncidentInput(**row.model_dump(exclude={"embedding", "embedding_model", "created_at"}))
    service.insert(data)
    assert service.repository.get(data.incident_id)
    assert service.repository.list(Filters())
    assert service.repository.health()["count"] == 1
    assert service.repository.import_conflicts([data])
    assert service.engine.answer(SearchRequest(query=data.symptom)).matched
    service.embedder.encode([data.search_text()])  # Cached-vector read.
    assert_closed(connections)


def test_rejected_operations_release_sqlite_handles(settings, connections):
    service = Service(settings)
    row = generate(1)[0]
    data = IncidentInput(**row.model_dump(exclude={"embedding", "embedding_model", "created_at"}))
    service.insert(data)
    with pytest.raises(DuplicateIncident):
        service.insert(data)
    with pytest.raises(ValueError, match="Embedding provider changed"):
        SQLiteRepository(settings.sqlite_path, "different-model")
    assert service.repository.health()["count"] == 1
    assert_closed(connections)
