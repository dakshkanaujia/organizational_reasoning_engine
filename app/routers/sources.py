"""GET /sources/{type} -- read-only corpus browse so reviewers can verify joins (section 12)."""
from __future__ import annotations

from fastapi import APIRouter, Query

from app.config import SOURCE_TYPES
from app.errors import not_found
from app.services import sources as sources_svc

router = APIRouter(tags=["sources"])


@router.get("/sources/{source_type}")
async def list_source(source_type: str, q: str | None = Query(None)):
    if source_type not in SOURCE_TYPES:
        raise not_found(f"Source type '{source_type}'")
    return sources_svc.list_source(source_type, q)
