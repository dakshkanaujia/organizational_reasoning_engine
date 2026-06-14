"""
POST /admin/reset -- wipe and rebuild local state (Execution PRD section 14.4).

Single-user and offline, so there is no concurrent traffic to protect: we simply delete the
SQLite file and the Chroma dir, then re-seed from /data (the same path as first boot). Requires
{confirm: true} to avoid an accidental wipe (section 16).
"""
from __future__ import annotations

from fastapi import APIRouter

from app.config import settings
from app.errors import ApiError
from app.models.schemas import ResetRequest
from app.repositories import database
from app.services import chroma_store, seed

router = APIRouter(tags=["admin"])


@router.post("/admin/reset")
async def reset(body: ResetRequest):
    if not body.confirm:
        raise ApiError("VALIDATION_ERROR", "Set {\"confirm\": true} to reset.", status=422)

    await database.close()
    if settings.sqlite_path.exists():
        settings.sqlite_path.unlink()
    chroma_store.reset_all()

    await database.connect()
    version = await seed.seed_if_needed()
    return {"dataset_version": version}


@router.get("/health")
async def health():
    """Liveness + per-dependency status (section 18.2)."""
    from app.services import embeddings

    db_ok = chroma_ok = True
    try:
        await database.get_meta("schema_version")
    except Exception:
        db_ok = False
    try:
        chroma_store.client()
    except Exception:
        chroma_ok = False

    return {
        "status": "ok" if (db_ok and chroma_ok) else "degraded",
        "db": db_ok,
        "chroma": chroma_ok,
        "embeddings": embeddings.is_loaded(),
        "llm": "replay" if settings.is_replay else ("configured" if settings.anthropic_api_key else "missing_key"),
        "dataset_version": await database.get_meta("dataset_version"),
        "demo_mode": settings.demo_mode,
    }
