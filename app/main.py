"""
FastAPI application entry point.

On first boot it initialises the schema, seeds the 13 questions, and indexes the corpus into
ChromaDB (idempotent -- section 18.3). Every error leaves through one handler that produces the
uniform error envelope (section 12). CORS is restricted to the known localhost origins (16).

Run with:  uvicorn app.main:app --port 8000
"""
from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.errors import ApiError
from app.repositories import database
from app.routers import (
    admin,
    expert,
    heuristics,
    investigate,
    metrics,
    questions,
    sources,
    v2,
)
from app.services import seed

logging.basicConfig(
    level=getattr(logging, settings.log_level, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("ore")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await database.connect()
    try:
        version = await seed.seed_if_needed()
        log.info("Startup complete. Dataset %s ready.", version)
    except Exception:  # noqa: BLE001 - seeding failure must be loud and fatal (section 15.4)
        log.exception("Seeding failed at startup.")
        raise
    yield
    await database.close()


app = FastAPI(title="Organizational Reasoning Engine", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request_id = request.headers.get("X-Request-Id", uuid.uuid4().hex[:12])
    response = await call_next(request)
    response.headers["X-Request-Id"] = request_id
    return response


# --- Uniform error envelope (section 12) ---
@app.exception_handler(ApiError)
async def _api_error(_: Request, exc: ApiError):
    return JSONResponse(
        status_code=exc.status,
        content={"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
    )


@app.exception_handler(RequestValidationError)
async def _validation_error(_: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"error": {"code": "VALIDATION_ERROR", "message": "Request validation failed",
                           "details": {"errors": exc.errors()}}},
    )


@app.exception_handler(Exception)
async def _internal_error(_: Request, exc: Exception):
    log.exception("Unhandled error")
    return JSONResponse(
        status_code=500,
        content={"error": {"code": "INTERNAL", "message": str(exc), "details": {}}},
    )


for r in (questions, investigate, expert, v2, heuristics, metrics, sources, admin):
    app.include_router(r.router)
