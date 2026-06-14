"""Heuristic library endpoints: list/search + detail with provenance & firing history (section 12)."""
from __future__ import annotations

from fastapi import APIRouter, Query

from app.errors import not_found
from app.repositories import heuristics_repo, learning_repo

router = APIRouter(tags=["heuristics"])


@router.get("/heuristics")
async def list_heuristics(q: str | None = Query(None), gap_type: str | None = Query(None),
                          sort: str = Query("recent")):
    items = await heuristics_repo.list_heuristics(q=q, gap_type=gap_type, sort=sort)
    return [h.model_dump() for h in items]


@router.get("/heuristics/{heuristic_id}")
async def heuristic_detail(heuristic_id: str):
    heuristic = await heuristics_repo.get(heuristic_id)
    if not heuristic:
        raise not_found(f"Heuristic '{heuristic_id}'")
    firings = await heuristics_repo.get_firings(heuristic_id)
    event = await learning_repo.get_learning_event(heuristic.source_question_id)
    expert = await learning_repo.get_expert_answer(heuristic.source_question_id)
    return {
        "heuristic": heuristic.model_dump(),
        "provenance": {
            "source_question_id": heuristic.source_question_id,
            "learning_event": event.model_dump() if event else None,
            "expert_answer": expert.model_dump() if expert else None,
        },
        "firings": firings,
    }
