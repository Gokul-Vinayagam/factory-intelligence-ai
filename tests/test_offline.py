import json
import socket
import subprocess
import sys
import types
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from streamlit.testing.v1 import AppTest

from app.client import APIError, call
from backend.api.main import app, get_service
from backend.schemas.models import IncidentInput
from backend.services.container import Service
from core.config import ROOT, Settings
from embeddings.local_model import write_manifest
from embeddings.providers import Embedder
from rag.engine import NO_MATCH
from rag.llm import OpenAICompatibleSelector
from scripts.generate_data import generate


@pytest.fixture
def no_network(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("Network forbidden during offline verification")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)


def test_no_credentials_or_cloud_sdks_required(settings, monkeypatch, no_network):
    for key in [
        "ASTRA_DB_API_ENDPOINT",
        "ASTRA_DB_APPLICATION_TOKEN",
        "LLM_API_KEY",
        "OPENAI_API_KEY",
        "API_WRITE_KEY",
    ]:
        monkeypatch.delenv(key, raising=False)
    with patch.dict(
        sys.modules, {"astrapy": None, "sentence_transformers": None, "huggingface_hub": None}
    ):
        service = Service(settings)
        assert service.settings.offline_mode
        assert service.repository.health()["provider"] == "sqlite"
        assert service.embedder.encode(["spindle vibration"])
        assert service.engine.selector.name == "deterministic"


@pytest.mark.parametrize(
    "options",
    [
        {"database_provider": "astra"},
        {"llm_provider": "openai-compatible", "llm_model": "anything"},
    ],
)
def test_offline_rejects_external_provider_configuration(options, no_network):
    with pytest.raises(ValidationError, match="external providers are disabled"):
        Settings(_env_file=None, offline_mode=True, **options)


@pytest.mark.parametrize(
    "url",
    [
        "https://external.example",
        "http://external.example",
        "http://127.0.0.1.external.example",
        "http://backend:8000",
        "http://user:pass@localhost:8000",
    ],
)
def test_frontend_rejects_remote_backend(url, monkeypatch, no_network):
    monkeypatch.setenv("BACKEND_URL", url)
    monkeypatch.setenv("OFFLINE_MODE", "true")
    monkeypatch.delenv("FACTORY_CONTAINER_NETWORK", raising=False)
    with pytest.raises(APIError, match="no request was sent"):
        call("POST", "/ask", json={"query": "private technician question"})


def test_llm_disabled_even_if_directly_called(settings, no_network):
    with pytest.raises(ValueError, match="no request was sent"):
        OpenAICompatibleSelector(settings).select("private question", [])


def test_offline_backend_and_all_pages(service, no_network):
    app.dependency_overrides[get_service] = lambda: service
    try:
        with TestClient(app) as client:
            assert client.get("/health").json()["offline_mode"]
            answer = client.post("/ask", json={"query": "CNC spindle bearing vibration"}).json()
            assert answer["matched"] and answer["answer_provider"] == "deterministic"
            assert answer["citations"] and answer["historical_fix_steps"]
            assert answer["estimated_downtime_range"] is not None
            assert (
                client.post("/ask", json={"query": "Explain medieval poetry"}).json()[
                    "interpretation"
                ]
                == NO_MATCH
            )
            reference = client.get("/docs")
            assert reference.status_code == 200
            assert "<script" not in reference.text and 'src="https:' not in reference.text

            def local_api(method, path, **kwargs):
                response = client.request(method, path, **kwargs)
                response.raise_for_status()
                return response.json()

            with patch("app.components.views.call", local_api):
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
    finally:
        app.dependency_overrides.clear()


def test_logged_incident_survives_separate_process_restart(settings, no_network):
    service = Service(settings)
    payload = IncidentInput.model_validate(
        generate(1)[0].model_dump(exclude={"embedding", "embedding_model", "created_at"})
    )
    payload.incident_id = "OFFLINE-RESTART"
    service.insert(payload)
    # Fresh interpreter proves persistence independently of Python caches/singletons.
    code = """
import json, socket, sys
def blocked(*args, **kwargs):
    raise AssertionError("Network forbidden")
socket.socket.connect = blocked
socket.socket.connect_ex = blocked
socket.getaddrinfo = blocked
from backend.services.container import Service
from backend.schemas.models import SearchRequest
from core.config import Settings
s = Settings.model_validate_json(sys.argv[1])
service = Service(s)
row = service.repository.get("OFFLINE-RESTART")
assert row and row.embedding
answer = service.engine.answer(SearchRequest(query="CNC spindle bearing vibration"))
assert "OFFLINE-RESTART" in answer.citations
print(json.dumps({"persisted": row.incident_id, "answer_provider": answer.answer_provider}))
"""
    result = subprocess.run(
        [sys.executable, "-c", code, settings.model_dump_json()],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(result.stdout)["persisted"] == "OFFLINE-RESTART"


def test_missing_local_model_fails_without_download(settings, no_network, tmp_path):
    settings.embedding_provider = "sentence-transformers"
    settings.embedding_model_path = tmp_path / "missing"
    with pytest.raises(ValueError, match="runtime never downloads"):
        Embedder(settings)


def model_fixture(settings, tmp_path):
    folder = tmp_path / "local-model"
    (folder / "1_Pooling").mkdir(parents=True)
    for name in ["modules.json", "config.json", "tokenizer.json", "1_Pooling/config.json"]:
        (folder / name).write_text("{}")
    (folder / "model.safetensors").write_bytes(b"mock weights, not a real MiniLM model")
    write_manifest(
        folder, settings.embedding_model, settings.embedding_revision, settings.embedding_dimension
    )
    settings.embedding_provider = "sentence-transformers"
    settings.embedding_model_path = folder
    return folder


def test_local_semantic_loader_is_local_only(settings, tmp_path, no_network):
    folder = model_fixture(settings, tmp_path)
    constructor = MagicMock()
    constructor.return_value.get_embedding_dimension.return_value = 384
    constructor.return_value.encode.return_value = np.ones((1, 384))
    module = types.ModuleType("sentence_transformers")
    module.SentenceTransformer = constructor
    with patch.dict(sys.modules, {"sentence_transformers": module}):
        embedder = Embedder(settings)
        assert len(embedder.encode(["spindle vibration"])[0]) == 384
    assert constructor.call_args.args == (str(folder),)
    assert constructor.call_args.kwargs["local_files_only"] is True
    assert constructor.call_args.kwargs["trust_remote_code"] is False
    (folder / "model.safetensors").write_bytes(b"changed weights")
    with pytest.raises(ValueError, match="changed or are incomplete"):
        Embedder(settings)


def test_model_identity_change_never_reuses_existing_vectors(service, settings, no_network):
    settings.embedding_dimension = 512
    with pytest.raises(ValueError, match="use a new store"):
        Service(settings)
    assert service.repository.get("SYN-0001") is not None
