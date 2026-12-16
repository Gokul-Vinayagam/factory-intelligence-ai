from backend.schemas.models import Incident
from core.config import Settings
from database.repositories import DuplicateIncident, SQLiteRepository
from embeddings.providers import Embedder
from rag.engine import RAGEngine
from rag.llm import DeterministicSelector, OpenAICompatibleSelector


class Service:
    def __init__(self, settings=None):
        self.settings = settings or Settings()
        self.embedder = Embedder(self.settings)
        if self.settings.database_provider == "astra":
            from database.astra_client import AstraRepository

            self.repository = AstraRepository(self.settings, self.embedder.identity)
        else:
            self.repository = SQLiteRepository(self.settings.sqlite_path, self.embedder.identity)
        selector = (
            DeterministicSelector()
            if self.settings.llm_provider == "deterministic"
            else OpenAICompatibleSelector(self.settings)
        )
        self.engine = RAGEngine(
            self.repository, self.embedder, self.settings.similarity_threshold, selector
        )

    def insert(self, data):
        row = Incident(
            **data.model_dump(),
            embedding=self.embedder.encode([data.search_text()])[0],
            embedding_model=self.embedder.identity,
        )
        self.repository.insert(row)
        return row

    def import_incidents(self, request):
        if not self.settings.offline_mode or not isinstance(self.repository, SQLiteRepository):
            raise ValueError("Bulk import requires offline SQLite mode")
        conflicts = self.repository.import_conflicts(request.incidents)
        if request.dry_run:
            return {
                "dry_run": True,
                "records": len(request.incidents),
                "conflicting_ids": conflicts,
                "ready": not conflicts,
                "inserted": 0,
            }
        if conflicts:
            raise DuplicateIncident("Import has duplicate IDs or content; no records were added")
        vectors = self.embedder.encode([i.search_text() for i in request.incidents])
        rows = [
            Incident(**i.model_dump(), embedding=vector, embedding_model=self.embedder.identity)
            for i, vector in zip(request.incidents, vectors, strict=True)
        ]
        # A single transaction also handles a competing insert after the preview.
        self.repository.insert_many(rows)
        return {
            "dry_run": False,
            "records": len(rows),
            "inserted": len(rows),
            "ready": True,
            "conflicting_ids": [],
        }
