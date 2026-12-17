import html
import json
import logging
import secrets
from contextlib import asynccontextmanager
from datetime import date
from functools import lru_cache
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import ValidationError

from backend.schemas.models import (
    Filters,
    ImportRequest,
    IncidentInput,
    Machine,
    SearchRequest,
    Severity,
)
from backend.services.container import Service
from core.logging import configure_logging
from database.repositories import DuplicateIncident, SQLiteRepository


@lru_cache
def get_service():
    return Service()


@asynccontextmanager
async def lifespan(app):
    configure_logging()
    yield


app = FastAPI(
    title="Factory Intelligence AI",
    version="0.4.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
)


@app.get("/docs", include_in_schema=False, response_class=HTMLResponse)
def offline_api_docs():
    return (
        "<html><head><title>Factory API reference</title></head><body><h1>Factory Intelligence AI API</h1><p>Local API reference. <a href='/openapi.json'>OpenAPI JSON</a></p><pre>"
        + html.escape(json.dumps(app.openapi(), indent=2))
        + "</pre></body></html>"
    )


@app.exception_handler(Exception)
async def unavailable(request: Request, exc: Exception):
    logging.getLogger("factory").error(f"dependency_failure type={type(exc).__name__}")
    return JSONResponse(
        status_code=503,
        content={
            "detail": "Service dependency unavailable. Check configuration and System Health."
        },
    )


@app.get("/health/live")
def live():
    return {"status": "ok", "version": "0.4.0"}


@app.get("/health")
def health(service=Depends(get_service)):
    return {
        "status": "ok",
        "database": service.repository.health(),
        "embedding_provider": service.embedder.provider,
        "embedding_identity": service.embedder.identity,
        "llm_provider": service.settings.llm_provider,
        "offline_mode": service.settings.offline_mode,
        "dataset_notice": "Bundled records are SYNTHETIC; user-added provenance may differ.",
        "writes_require_key": bool(service.settings.api_write_key.get_secret_value()),
    }


@app.post("/search")
def search(body: SearchRequest, service=Depends(get_service)):
    return {
        "hits": [
            h.model_dump(mode="json", exclude={"incident": {"embedding"}})
            for h in service.engine.retrieve(body)
        ]
    }


@app.post("/ask")
def ask(body: SearchRequest, service=Depends(get_service)):
    return service.engine.answer(body).model_dump(
        mode="json", exclude={"historical_incidents": {"__all__": {"incident": {"embedding"}}}}
    )


@app.get("/incidents")
def incidents(
    machine: Machine | None = None,
    severity: Severity | None = None,
    min_downtime: float | None = Query(None, ge=0),
    max_downtime: float | None = Query(None, ge=0),
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0, le=2147483647),
    q: str = Query(
        "",
        max_length=200,
        description="Literal search across SQLite records; legacy adapters do not apply it.",
    ),
    sort: Literal["date", "downtime_hours", "machine", "incident_id"] = Query(
        "date", description="SQLite ordering; legacy adapters retain their native ordering."
    ),
    service=Depends(get_service),
):
    try:
        filters = Filters(
            machine=machine,
            severity=severity,
            min_downtime=min_downtime,
            max_downtime=max_downtime,
            date_from=date_from,
            date_to=date_to,
        )
    except ValidationError as exc:
        raise HTTPException(422, "Invalid filter range") from exc
    total = None
    if isinstance(service.repository, SQLiteRepository):
        rows, total = service.repository.page(filters, limit, offset, q.strip(), sort)
    else:
        rows = service.repository.list(filters, limit, offset)
    return {
        "incidents": [i.model_dump(mode="json", exclude={"embedding"}) for i in rows],
        "limit": limit,
        "offset": offset,
        "returned": len(rows),
        "total": total,
        "total_exact": total is not None,
    }


@app.get("/analytics")
def analytics(machine: Machine | None = None, service=Depends(get_service)):
    if not isinstance(service.repository, SQLiteRepository):
        return {"available": False, "count_exact": False}
    return {"available": True, **service.repository.summary(Filters(machine=machine))}


@app.get("/incidents/{incident_id}")
def incident(incident_id: str, service=Depends(get_service)):
    row = service.repository.get(incident_id)
    if row is None:
        raise HTTPException(404, "Incident not found")
    return row.model_dump(mode="json", exclude={"embedding"})


@app.post("/incidents", status_code=201)
def create_incident(body: IncidentInput, x_api_key: str = Header(""), service=Depends(get_service)):
    key = service.settings.api_write_key.get_secret_value()
    if key and not secrets.compare_digest(key, x_api_key):
        raise HTTPException(401, "Valid write API key required")
    try:
        return service.insert(body).model_dump(mode="json", exclude={"embedding"})
    except DuplicateIncident as exc:
        raise HTTPException(409, str(exc)) from exc


@app.post("/incidents/import")
def import_incidents(
    body: ImportRequest, x_api_key: str = Header(""), service=Depends(get_service)
):
    key = service.settings.api_write_key.get_secret_value()
    if not body.dry_run and key and not secrets.compare_digest(key, x_api_key):
        raise HTTPException(401, "Valid write API key required")
    try:
        return service.import_incidents(body)
    except DuplicateIncident as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(
            422, "Bulk import requires valid records and offline SQLite mode"
        ) from exc
