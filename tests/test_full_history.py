from collections import Counter
from datetime import date
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from backend.api.main import app, get_service
from backend.schemas.models import Filters
from core.config import ROOT


@pytest.fixture
def history(service):
    original = service.repository.list(Filters())
    base = original[0]
    # Reuse existing vectors in disposable stores; never alter the bundled corpus.
    extra = [
        base.model_copy(
            update={
                "incident_id": f"FULL-{i:04d}",
                "symptom": f"Archive observation {i}",
                "root_cause": "Older Straße 100% ' bearing issue" if i == 0 else "Archive cause",
                "date": date(2020, 1, 1),
                "downtime_hours": 10.0,
                "synthetic_data": False,
            }
        )
        for i in range(1105)
    ]
    service.repository.insert_many(extra)
    return service, original + extra


def test_aggregates_cover_records_beyond_first_thousand(history):
    service, rows = history
    data = service.repository.summary(Filters())
    assert data["count_exact"] and data["count"] == 1205
    assert data["synthetic"] == 100
    assert data["average_downtime"] == pytest.approx(
        sum(r.downtime_hours for r in rows) / len(rows)
    )
    assert data["high_critical"] == sum(r.severity in {"high", "critical"} for r in rows)
    assert {r["machine"]: r["incidents"] for r in data["machines"]} == Counter(
        r.machine for r in rows
    )
    assert next(r for r in data["trend"] if r["month"] == "2020-01")["downtime_hours"] == 11050
    assert data["causes"][0]["root_cause"] == "Archive cause"
    assert data["causes"][0]["incidents"] == 1104
    filtered = service.repository.summary(Filters(machine="Press", min_downtime=2))
    expected = [r for r in rows if r.machine == "Press" and r.downtime_hours >= 2]
    assert filtered["count"] == len(expected)
    assert sum(r["incidents"] for r in filtered["machines"]) == len(expected)


def test_pages_search_and_sort_use_entire_database(history):
    service, rows = history
    repo = service.repository
    ids = []
    for offset in range(0, len(rows), 100):
        page, total = repo.page(Filters(), limit=100, offset=offset)
        assert total == len(rows)
        ids.extend(r.incident_id for r in page)
    assert len(ids) == len(set(ids)) == 1205
    assert set(ids) == {r.incident_id for r in rows}
    page, count = repo.page(Filters(), query="STRASSE 100% '")
    assert count == 1 and page[0].incident_id == "FULL-0000"
    assert repo.page(Filters(), query="' OR 1=1 --")[1] == 0
    assert repo.page(Filters(), offset=11000)[0] == []
    for sort, key in [
        ("incident_id", lambda r: r.incident_id),
        ("machine", lambda r: (r.machine, r.incident_id)),
        ("downtime_hours", lambda r: (-r.downtime_hours, r.incident_id)),
    ]:
        page, _ = repo.page(Filters(), sort=sort, limit=20)
        assert [r.incident_id for r in page] == [r.incident_id for r in sorted(rows, key=key)[:20]]


def test_api_validation_full_totals_and_no_vectors(history):
    service, _ = history
    app.dependency_overrides[get_service] = lambda: service
    try:
        with TestClient(app) as client:
            assert client.get("/analytics").json()["count"] == 1205
            assert client.get("/analytics?machine=invalid").status_code == 422
            for params in [
                {"q": "x" * 201},
                {"sort": "date; DROP TABLE incidents"},
                {"offset": -1},
            ]:
                assert client.get("/incidents", params=params).status_code == 422
            result = client.get("/incidents", params={"q": "FULL-0000"}).json()
            assert result["total"] == 1 and result["total_exact"]
            assert "embedding" not in result["incidents"][0]
            assert client.get("/incidents?offset=11000").status_code == 200
    finally:
        app.dependency_overrides.clear()


def test_dashboard_paging_and_filter_reset(history):
    service, _ = history
    app.dependency_overrides[get_service] = lambda: service
    try:
        with TestClient(app) as api:

            def local(method, path, **kwargs):
                response = api.request(method, path, **kwargs)
                response.raise_for_status()
                return response.json()

            with patch("app.components.views.call", local):
                ui = AppTest.from_file(ROOT / "streamlit_app.py").run(timeout=30)
                assert ui.metric[0].value == "1205"
                ui.sidebar.radio[0].set_value("Incident Explorer").run()
                next(b for b in ui.button if b.label == "Next page").click().run()
                assert "Page 2 of 13" in " ".join(c.value for c in ui.caption)
                ui.text_input[0].set_value("FULL-0000").run()
                assert "1 shown" in " ".join(c.value for c in ui.caption)
                assert "Page 1 of 1" in " ".join(c.value for c in ui.caption)
                assert next(b for b in ui.button if b.label == "Next page").disabled
                ui.sidebar.radio[0].set_value("Analytics").run()
                assert ui.metric[0].value == "1205"
                assert not ui.exception
    finally:
        app.dependency_overrides.clear()


def test_empty_summary(settings):
    from backend.services.container import Service

    report = Service(settings).repository.summary(Filters())
    assert report["count"] == report["average_downtime"] == report["synthetic"] == 0
    assert report["machines"] == report["causes"] == report["trend"] == []


def test_summary_is_consistent_during_concurrent_insert(service, monkeypatch):
    repo = service.repository
    row = repo.get("SYN-0001").model_copy(
        update={"incident_id": "CONCURRENT-SUMMARY", "symptom": "Concurrent snapshot observation"}
    )
    connect = repo.connect
    written = []

    def traced():
        db = connect()

        def after_totals(sql):
            if sql.startswith("SELECT machine,") and not written:
                written.append(True)
                repo.insert(row)

        db.set_trace_callback(after_totals)
        return db

    monkeypatch.setattr(repo, "connect", traced)
    data = repo.summary(Filters())
    assert written and repo.health()["count"] == 101
    assert data["count"] == sum(r["incidents"] for r in data["machines"]) == 100
