from backend.schemas.models import Incident
from core.config import Settings
from database.repositories import SQLiteRepository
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
