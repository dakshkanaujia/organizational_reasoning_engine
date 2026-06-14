"""
POST /v2 -- run the heuristic-driven V2 investigation (idempotent, section 12).

Guard: a V1 trace must exist, so there is a baseline to compare against (-> 409 otherwise). We
deliberately do NOT require this question's own learning event: that is what enables the marquee
*transfer* demo (run V2 on Q7 and watch a heuristic learned from Q1 fire on it, section 10.5).
The library applies whatever rules it has learned, from any question.

Returns the V2 trace plus the full comparison payload so the UI can render the climax view in
one round-trip.
"""
from __future__ import annotations

from fastapi import APIRouter

from app.errors import invalid_transition, llm_unavailable, not_found
from app.models.schemas import V2Request
from app.repositories import traces_repo, questions_repo
from app.services import comparison, llm, metrics, pipeline

router = APIRouter(tags=["pipeline"])


@router.post("/v2")
async def run_v2(body: V2Request):
    q = await questions_repo.get(body.question_id)
    if not q:
        raise not_found(f"Question '{body.question_id}'")
    v1 = await traces_repo.get(body.question_id, 1)
    if not v1:
        raise invalid_transition("Cannot run V2 before a V1 investigation exists.")

    try:
        trace = await pipeline.investigate(body.question_id, version=2)
    except llm.LLMUnavailableError as exc:
        raise llm_unavailable(str(exc))

    comp = await comparison.build(body.question_id)
    await metrics.snapshot_and_get()  # refresh dashboard snapshot after the loop closes
    return {"trace": trace.model_dump(), "degraded": trace.degraded, "comparison": comp}
