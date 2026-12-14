import os

import uvicorn

from backend.services.container import Service
from core.config import Settings
from scripts.seed import seed


def main():
    settings = Settings()
    if settings.database_provider == "sqlite":
        service = Service(settings)
        if service.repository.health()["count"] == 0:
            print(seed(service))
    uvicorn.run(
        "backend.api.main:app",
        host=os.getenv("FACTORY_BIND_HOST", "127.0.0.1"),
        port=8000,
        access_log=False,
    )


if __name__ == "__main__":
    main()
