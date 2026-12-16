import hashlib
import json
import os
import socket
import sqlite3
import subprocess
import sys
from unittest.mock import patch

import httpx
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from app.client import APIError, call
from app.components.presentation import evidence_brief, safe_csv
from backend.api.main import app, get_service
from backend.schemas.models import SearchRequest
from backend.services.container import Service
from core.config import ROOT
from database.backup import copy_snapshot, inspect_snapshot


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("Recovery and workflow must not contact external services")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)


def test_backup_restore_preserves_data_identity_and_search(service, settings, tmp_path):
    original = service.repository.get("SYN-0001")
    saved = original.model_copy(
        update={
            "incident_id": "USR-RECOVERY",
            "symptom": "Spindle bearing vibration recovery observation",
        }
    )
    service.repository.insert(saved)
    backup = tmp_path / "backups/maintenance.db"
    report = copy_snapshot(settings.sqlite_path, backup)
    assert report["records"] == 101 and report["embedding_identity"] == service.embedder.identity
    assert report["sha256"] == hashlib.sha256(backup.read_bytes()).hexdigest()
    if os.name == "posix":
        assert backup.stat().st_mode & 0o777 == 0o600
    recovered = tmp_path / "recovered.db"
    assert copy_snapshot(backup, recovered)["records"] == 101
    restarted = Service(settings.model_copy(update={"sqlite_path": recovered}))
    assert restarted.repository.get("USR-RECOVERY").model_dump() == saved.model_dump()
    assert restarted.engine.answer(SearchRequest(query="USR-RECOVERY")).citations == [
        "USR-RECOVERY"
    ]
    assert restarted.engine.answer(SearchRequest(query="spindel vibratoin")).matched
    assert service.repository.health()["count"] == 101


def test_live_wal_snapshot_excludes_uncommitted_transaction(service, settings, tmp_path):
    with sqlite3.connect(settings.sqlite_path) as writer:
        writer.execute("UPDATE incidents SET severity='critical' WHERE id='SYN-0001'")
        # Uncommitted payload/index mismatch must not enter the consistent snapshot.
        target = tmp_path / "live.db"
        assert copy_snapshot(settings.sqlite_path, target)["records"] == 100
        writer.rollback()
    assert inspect_snapshot(target)["records"] == 100


def test_never_overwrites_existing_database_or_backup(service, settings, tmp_path):
    destination = tmp_path / "existing.db"
    destination.write_bytes(b"keep this data")
    with pytest.raises(FileExistsError):
        copy_snapshot(settings.sqlite_path, destination)
    assert destination.read_bytes() == b"keep this data"
    with pytest.raises(FileExistsError):
        copy_snapshot(settings.sqlite_path, settings.sqlite_path)
    assert service.repository.health()["count"] == 100


@pytest.mark.parametrize("damage", ["corrupt", "metadata", "identity", "dimension", "payload"])
def test_recovery_rejects_invalid_backups_without_publishing(service, settings, tmp_path, damage):
    backup = tmp_path / "damaged.db"
    copy_snapshot(settings.sqlite_path, backup)
    if damage == "corrupt":
        backup.write_bytes(b"not a database")
    else:
        with sqlite3.connect(backup) as db:
            if damage == "metadata":
                db.execute("UPDATE incidents SET machine='Press' WHERE id='SYN-0001'")
            elif damage == "identity":
                db.execute("UPDATE metadata SET value='hash:word12-v1:512'")
            else:
                payload = json.loads(
                    db.execute("SELECT payload FROM incidents WHERE id='SYN-0001'").fetchone()[0]
                )
                if damage == "dimension":
                    payload["embedding"] = [1.0]
                else:
                    payload["downtime_hours"] = -1
                db.execute(
                    "UPDATE incidents SET payload=? WHERE id='SYN-0001'", (json.dumps(payload),)
                )
    output = tmp_path / "must-not-exist.db"
    with pytest.raises((ValueError, sqlite3.Error)):
        copy_snapshot(backup, output)
    assert not output.exists()
    assert service.repository.health()["count"] == 100


def test_documented_backup_cli(service, settings, tmp_path):
    target = tmp_path / "cli.db"
    commands = [
        ["create", "--source", str(settings.sqlite_path), "--output", str(target)],
        ["verify", str(target)],
        ["restore", str(target), "--output", str(tmp_path / "restored.db")],
    ]
    for args in commands:
        result = subprocess.run(
            [sys.executable, "-m", "scripts.backup", *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        assert json.loads(result.stdout)["records"] == 100
    failed = subprocess.run(
        [sys.executable, "-m", "scripts.backup", *commands[0]],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert failed.returncode == 1 and "not overwritten" in failed.stderr


def test_csv_export_neutralizes_formulas_and_keeps_numbers():
    frame = pd.DataFrame(
        {
            "text": [
                '=HYPERLINK("https://example.invalid")',
                "  +CMD",
                "-CMD",
                "@SUM(1)",
                "ordinary",
            ],
            "hours": [1, 2, 3, 4, 5],
        }
    )
    csv = safe_csv(frame)
    assert "'=HYPERLINK" in csv and "'  +CMD" in csv and "'-CMD" in csv and "'@SUM" in csv
    assert "ordinary,5" in csv
    assert frame.text[0].startswith("=")  # Never change the stored data.


def test_evidence_export_contains_citations_actions_and_limitations(service):
    query = "spindle vibration bearing"
    answer = service.engine.answer(SearchRequest(query=query)).model_dump(mode="json")
    text = evidence_brief(query, answer)
    assert query in text and answer["safety_warning"] in text
    assert "SYNTHETIC demonstration" in text and "Provider: deterministic" in text
    for hit in answer["historical_incidents"]:
        record = hit["incident"]
        assert record["incident_id"] in text
        assert all(step in text for step in record["fix_steps"])


@pytest.mark.parametrize(
    "status,expected",
    [(409, "already recorded"), (422, "details need attention"), (503, "local service")],
)
def test_friendly_api_errors_do_not_expose_raw_responses(status, expected):
    response = httpx.Response(status, text="private internal details")
    with patch("app.client.httpx.Client") as client:
        client.return_value.__enter__.return_value.request.return_value = response
        with pytest.raises(APIError, match=expected) as error:
            call("POST", "/incidents", json={})
    assert "private internal" not in str(error.value)


def test_dashboard_quick_navigation_stale_results_and_record_details(service):
    app.dependency_overrides[get_service] = lambda: service
    try:
        with TestClient(app) as client:

            def local_api(method, path, **kwargs):
                response = client.request(method, path, **kwargs)
                response.raise_for_status()
                return response.json()

            with patch("app.components.views.call", local_api):
                ui = AppTest.from_file(ROOT / "streamlit_app.py").run(timeout=30)
                ui.button[0].click().run(timeout=30)
                assert ui.sidebar.radio[0].value == "AI Breakdown Copilot"
                ui.button[0].click().run(timeout=30)
                assert ui.session_state.answer["matched"]
                ui.text_area[0].set_value("Different observed symptom").run(timeout=30)
                assert any("Search again" in info.value for info in ui.info)
                ui.sidebar.radio[0].set_value("Incident Explorer").run(timeout=30)
                assert any("Record SYN-" in h.value for h in ui.subheader)
                assert any("Historical actions" in md.value for md in ui.markdown)
                assert not ui.exception
    finally:
        app.dependency_overrides.clear()
