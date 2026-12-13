import pytest

from backend.services.container import Service
from core.config import Settings
from scripts.generate_data import generate


@pytest.fixture
def settings(tmp_path):
    return Settings(
        _env_file=None,
        database_provider="sqlite",
        embedding_provider="hash",
        llm_provider="deterministic",
        api_write_key="",
        sqlite_path=tmp_path / "incidents.db",
        embedding_cache=tmp_path / "vectors.db",
    )


@pytest.fixture
def service(settings):
    service = Service(settings)
    rows = generate(100)
    for row, vector in zip(
        rows, service.embedder.encode([r.search_text() for r in rows]), strict=True
    ):
        row.embedding, row.embedding_model = vector, service.embedder.identity
        service.repository.insert(row)
    return service
