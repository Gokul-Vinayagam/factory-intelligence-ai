import math
from datetime import date, timedelta

import numpy as np
import pytest
from pydantic import ValidationError

from backend.schemas.models import Filters, Incident, IncidentInput, SearchRequest
from core.config import Settings
from database.repositories import DuplicateIncident, SQLiteRepository
from embeddings.providers import Embedder, cosine
from rag.engine import NO_MATCH
from scripts.generate_data import generate
from scripts.validate_data import load_dataset


def test_dataset():
    assert len(load_dataset()) == 500
    assert [r.model_dump() for r in generate()] == [r.model_dump() for r in generate()]


@pytest.mark.parametrize(
    "field,value",
    [
        ("downtime_hours", -1),
        ("downtime_hours", math.nan),
        ("downtime_hours", math.inf),
        ("machine", "Rocket"),
        ("severity", "urgent"),
        ("symptom", " "),
        ("fix_steps", []),
        ("components", []),
        ("incident_id", "bad/id"),
        ("date", str(date.today() + timedelta(days=1))),
        ("embedding", [math.nan]),
        ("unexpected", "field"),
    ],
)
def test_invalid_record(field, value):
    row = generate(1)[0].model_dump()
    row[field] = value
    with pytest.raises(ValidationError):
        Incident.model_validate(row)


@pytest.mark.parametrize(
    "data",
    [{"min_downtime": 5, "max_downtime": 1}, {"date_from": "2025-01-01", "date_to": "2024-01-01"}],
)
def test_invalid_ranges(data):
    with pytest.raises(ValidationError):
        Filters(**data)


def test_query_and_input_validation():
    assert SearchRequest(query="  spindle   vibration ").query == "spindle vibration"
    for query in [" ", "!!!", "a" * 1001]:
        with pytest.raises(ValidationError):
            SearchRequest(query=query)
    with pytest.raises(ValidationError):
        IncidentInput.model_validate(generate(1)[0].model_dump())


@pytest.mark.parametrize(
    "options",
    [
        {
            "database_provider": "astra",
            "astra_db_api_endpoint": "",
            "astra_db_application_token": "",
        },
        {"llm_provider": "openai-compatible", "llm_model": ""},
    ],
)
def test_credentials(options):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, offline_mode=False, **options)


def test_embeddings_cache(settings, monkeypatch):
    e = Embedder(settings)
    vector = e.encode(["Spindle vibration"])[0]
    assert len(vector) == 384 and np.linalg.norm(vector) == pytest.approx(1)
    monkeypatch.setattr(e.model, "transform", lambda _: pytest.fail("Cache miss"))
    assert e.encode([" spindle   VIBRATION "])[0] == vector
    assert e.encode([]) == []
    assert cosine([0, 0], [1, 1]) == 0


def test_ranking_citations_downtime(service):
    result = service.engine.answer(
        SearchRequest(
            query="CNC spindle vibration bearing wear at high speed", filters=Filters(machine="CNC")
        )
    )
    assert result.matched and result.citations
    assert all(h.incident.root_cause == "Spindle bearing wear" for h in result.historical_incidents)
    assert all(f.incident_id in result.citations for f in result.historical_fix_steps)
    values = [h.incident.downtime_hours for h in result.historical_incidents]
    assert result.estimated_downtime_range == (min(values), max(values))
    assert result.confidence == "limited" and "SYNTHETIC" in result.uncertainty


def test_sparse_evidence_no_estimate(service):
    answer = service.engine.answer(SearchRequest(query="CNC spindle bearing vibration", top_k=1))
    assert answer.matched and answer.estimated_downtime_range is None


@pytest.mark.parametrize(
    "query", ["Explain medieval poetry", "What is the capital of Argentina?", "zzxxxyy qqqqq"]
)
def test_abstention(service, query):
    answer = service.engine.answer(SearchRequest(query=query))
    assert not answer.matched and answer.interpretation == NO_MATCH
    assert answer.citations == [] and answer.possible_root_causes == []


@pytest.mark.parametrize(
    "filters",
    [
        Filters(machine="Press"),
        Filters(severity="high"),
        Filters(min_downtime=4),
        Filters(max_downtime=2),
        Filters(date_from="2024-02-01"),
        Filters(date_to="2024-02-01"),
        Filters(machine="CNC", severity="medium", min_downtime=0, max_downtime=10),
    ],
)
def test_filters(service, filters):
    rows = service.repository.list(filters)
    hits = service.repository.search(
        service.embedder.encode(["pressure vibration oil"])[0], filters, 20
    )
    assert rows and hits
    assert all(filters.matches(r) for r in rows)
    assert all(filters.matches(r) for r, _ in hits)


def test_persistence_duplicates_and_identity(service, settings):
    row = service.repository.get("SYN-0001")
    for data in [row, row.model_copy(update={"incident_id": "DIFFERENT-ID"})]:
        with pytest.raises(DuplicateIncident):
            service.repository.insert(data)
    with pytest.raises(ValueError):
        SQLiteRepository(settings.sqlite_path, "other:model:384")
    with pytest.raises(ValueError):
        service.repository.insert(row.model_copy(update={"embedding_model": "invalid"}))
    new = IncidentInput.model_validate(
        row.model_dump(exclude={"embedding", "embedding_model", "created_at"})
    )
    new.incident_id, new.symptom = "USR-TEST", "Spindle vibration on another test fixture"
    service.insert(new)
    reloaded = SQLiteRepository(settings.sqlite_path, service.embedder.identity)
    assert reloaded.get("USR-TEST").embedding and reloaded.health()["count"] == 101
    assert reloaded.get("missing") is None


def test_llm_failure_fallback(service):
    class Broken:
        name = "broken"

        def select(self, query, hits):
            raise ValueError("Untrusted response")

    service.engine.selector = Broken()
    answer = service.engine.answer(SearchRequest(query="CNC spindle bearing vibration"))
    assert answer.matched and answer.answer_provider.startswith("deterministic")
