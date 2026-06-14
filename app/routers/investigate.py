"""POST /investigate -- run the V1 investigation (idempotent, section 12)."""
from __future__ import annotations

from fastapi import APIRouter

from app.errors import llm_unavailable, not_found
from app.models.schemas import InvestigateRequest
from app.services import llm, pipeline

router = APIRouter(tags=["pipeline"])


@router.post("/investigate")
async def investigate(body: InvestigateRequest):
    try:
        trace = await pipeline.investigate(body.question_id, version=1)
    except KeyError:
        raise not_found(f"Question '{body.question_id}'")
    except llm.LLMUnavailableError as exc:
        raise llm_unavailable(str(exc))
    return {"trace": trace.model_dump(), "degraded": trace.degraded}
