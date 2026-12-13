from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")
    database_provider: Literal["sqlite", "astra"] = "sqlite"
    sqlite_path: Path = ROOT / "runtime/incidents.db"
    embedding_provider: Literal["hash", "sentence-transformers"] = "hash"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_revision: str = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
    embedding_dimension: int = Field(384, ge=32, le=4096)
    embedding_cache: Path = ROOT / "runtime/embeddings.db"
    similarity_threshold: float = Field(0.32, ge=0, le=1)
    astra_db_api_endpoint: str = ""
    astra_db_application_token: SecretStr = SecretStr("")
    astra_db_collection: str = "incidents_minilm_v1"
    astra_db_keyspace: str = "default_keyspace"
    llm_provider: Literal["deterministic", "openai-compatible"] = "deterministic"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: SecretStr = SecretStr("")
    llm_model: str = ""
    api_write_key: SecretStr = SecretStr("")

    @model_validator(mode="after")
    def credentials(self):
        if self.database_provider == "astra" and not (
            self.astra_db_api_endpoint and self.astra_db_application_token.get_secret_value()
        ):
            raise ValueError("ASTRA_DB_API_ENDPOINT and ASTRA_DB_APPLICATION_TOKEN are required")
        if self.llm_provider == "openai-compatible" and not self.llm_model:
            raise ValueError("LLM_MODEL is required")
        return self
