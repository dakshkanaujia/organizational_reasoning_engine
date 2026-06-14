"""GET /metrics -- live six-metric scoreboard + snapshot history (section 11/12)."""
from __future__ import annotations

from fastapi import APIRouter

from app.repositories import heuristics_repo
from app.services import metrics as metrics_svc

router = APIRouter(tags=["metrics"])


@router.get("/metrics")
async def get_metrics():
    data = await metrics_svc.snapshot_and_get()
    data["heuristics_created"] = await heuristics_repo.created_timeline()
    return data
