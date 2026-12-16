import socket
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from backend.api.main import app, get_service
from backend.schemas.models import Filters, Hit, SearchRequest
from core.config import ROOT
from evaluation.query_assistance import evaluate_cases
from rag.engine import NO_MATCH, tokens
from rag.query import assist_query


@pytest.fixture(autouse=True)
def network_denied(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("Search upgrade must work without network access")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)


def test_harder_queries_and_abstention(service):
    rows = evaluate_cases(service.engine)
    assert len(rows) == 16
    assert all(row["correct"] for row in rows), [r for r in rows if not r["correct"]]


def test_assistance_is_explicit_optional_and_preserves_vectors(service):
    original = service.repository.get("SYN-0001").model_dump()
    request = SearchRequest(query="spindel vibratoin")
    answer = service.engine.answer(request)
    assert answer.matched and answer.answer_provider == "deterministic"
    assert answer.query_adjustments == ["spindel → spindle", "vibratoin → vibration"]
    assert all(h.match_method == "assisted_query" for h in answer.historical_incidents)
    assert all(h.retrieval_query == "spindle vibration" for h in answer.historical_incidents)
    for hit in answer.historical_incidents:
        assert hit.matched_terms
        assert set(hit.matched_terms) <= tokens(hit.incident.search_text())
        assert set(hit.matched_terms) <= tokens(hit.retrieval_query)
    raw = service.engine.answer(request.model_copy(update={"query_assistance": False}))
    assert not raw.matched and raw.interpretation == NO_MATCH
    assert raw.query_adjustments == []
    assert service.embedder.identity == "hash:word12-v1:384"
    assert service.repository.get("SYN-0001").model_dump() == original


def test_normalizer_uses_word_boundaries_and_never_infers_causes():
    assert assist_query("ATC atc photo eye") == (
        "tool changer tool changer photoelectric sensor",
        ["ATC → tool changer", "atc → tool changer", "photo eye → photoelectric sensor"],
    )
    assert assist_query("spindel spindel")[1] == ["spindel → spindle"]
    assert assist_query("watch noise unexplained") == ("watch noise unexplained", [])


@pytest.mark.parametrize("identifier", ["SYN-0001", "syn-0001"])
def test_exact_id_is_not_a_similarity_or_diagnosis_claim(service, identifier):
    answer = service.engine.answer(SearchRequest(query=identifier))
    assert answer.citations == ["SYN-0001"]
    assert answer.evidence_status == "sparse"
    assert answer.estimated_downtime_range is None
    hit = answer.historical_incidents[0]
    assert hit.match_method == "incident_id" and hit.score == 1
    assert hit.similarity != 1
    assert not hit.matched_terms
    assert answer.evidence_groups[0].observed_downtime_range is None


@pytest.mark.parametrize(
    "filters",
    [
        Filters(machine="Press"),
        Filters(min_downtime=8000),
        Filters(date_from="2026-01-01"),
    ],
)
def test_id_lookup_respects_hard_filters(service, filters):
    assert not service.engine.retrieve(SearchRequest(query="SYN-0001", filters=filters))


def test_arbitrary_existing_id_and_unknown_reserved_id(service):
    original = service.repository.get("SYN-0001")
    incident = original.model_copy(
        update={"incident_id": "ATC-001", "symptom": "Distinct logged spindle vibration"}
    )
    service.repository.insert(incident)
    assert service.engine.answer(SearchRequest(query="ATC-001")).citations == ["ATC-001"]
    assert service.engine.answer(SearchRequest(query="ATC-001")).query_adjustments == []
    assert not service.engine.retrieve(SearchRequest(query="USR-NOT-FOUND"))


def test_groups_only_summarize_retrieved_records(service):
    request = SearchRequest(query="spindle bearing vibration")
    answer = service.engine.answer(request)
    assert answer.evidence_status == "consistent"
    group = answer.evidence_groups[0]
    assert group.record_count == len(answer.historical_incidents)
    assert group.citations == answer.citations
    assert group.synthetic_data and answer.confidence == "limited"
    assert group.observed_downtime_range == answer.estimated_downtime_range
    assert group.root_cause == answer.historical_incidents[0].incident.root_cause
    assert set(group.citations) == {f.incident_id for f in answer.historical_fix_steps}

    rows = service.repository.list(Filters(), limit=100)
    coherent = [i for i in rows if i.root_cause == group.root_cause][:3]
    other = next(i for i in rows if i.root_cause != group.root_cause)
    hits = [Hit(incident=i, similarity=0.7, score=0.7) for i in [*coherent, other]]
    with patch.object(service.engine, "retrieve", return_value=hits):
        mixed = service.engine.answer(request)
    assert mixed.evidence_status == "mixed"
    assert mixed.estimated_downtime_range is None
    assert "different causes" in mixed.uncertainty
    first, second = mixed.evidence_groups
    assert first.record_count == 3 and second.record_count == 1
    assert first.observed_downtime_range == (
        min(i.downtime_hours for i in coherent),
        max(i.downtime_hours for i in coherent),
    )
    assert second.observed_downtime_range is None
    assert second.citations == [other.incident_id]
    assert set(first.citations).isdisjoint(second.citations)


def test_unrelated_query_cannot_match_only_machine_name(service):
    for query in [
        "compressor",
        "CNC quantum flux alarm QXZ999",
        "Compressor blockchain timestamp mismatch",
    ]:
        answer = service.engine.answer(SearchRequest(query=query))
        assert not answer.matched and answer.interpretation == NO_MATCH
        assert answer.evidence_status == "none" and not answer.evidence_groups
        assert not answer.citations and not answer.historical_fix_steps


def test_api_and_dashboard_assisted_lookup_and_raw_mode(service):
    app.dependency_overrides[get_service] = lambda: service
    try:
        with TestClient(app) as client:
            assisted = client.post("/search", json={"query": "spindel vibratoin"})
            assert assisted.status_code == 200
            assert assisted.json()["hits"][0]["match_method"] == "assisted_query"
            assert "embedding" not in assisted.json()["hits"][0]["incident"]
            assert (
                client.post(
                    "/search", json={"query": "spindel vibratoin", "query_assistance": False}
                ).json()["hits"]
                == []
            )
            assert (
                client.post(
                    "/ask", json={"query": "spindel vibratoin", "query_assistance": "invalid"}
                ).status_code
                == 422
            )

            def local_api(method, path, **kwargs):
                response = client.request(method, path, **kwargs)
                response.raise_for_status()
                return response.json()

            with patch("app.components.views.call", local_api):
                ui = AppTest.from_file(ROOT / "streamlit_app.py").run(timeout=30)
                ui.sidebar.radio[0].set_value("AI Breakdown Copilot").run(timeout=30)
                ui.text_area[0].set_value("spindel vibratoin")
                ui.button[0].click().run(timeout=30)
                assert not ui.exception
                assert ui.session_state.answer["evidence_status"] == "consistent"
                assert any("spindel → spindle" in c.value for c in ui.caption)
                ui.checkbox[0].uncheck().run(timeout=30)
                ui.button[0].click().run(timeout=30)
                assert not ui.exception and not ui.session_state.answer["matched"]
                ui.text_area[0].set_value("SYN-0001")
                ui.button[0].click().run(timeout=30)
                assert not ui.exception and ui.session_state.answer["citations"] == ["SYN-0001"]
    finally:
        app.dependency_overrides.clear()
