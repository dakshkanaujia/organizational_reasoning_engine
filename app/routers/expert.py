"""
POST /expert -- submit the expert answer, then synchronously classify the gap and compile a
heuristic (Execution PRD section 10.1) so the UI can immediately show "Gap analysis complete.
Heuristic extracted."

Guard: an expert answer requires a V1 trace to exist (you cannot correct an answer that was
never produced) -> 409 INVALID_STATE_TRANSITION otherwise.
"""
from __future__ import annotations

from fastapi import APIRouter

from app.errors import invalid_transition, llm_unavailable, not_found
from app.models.schemas import ExpertRequest
from app.repositories import learning_repo, questions_repo, traces_repo
from app.services import gap_classifier, heuristics, llm

router = APIRouter(tags=["learning"])


@router.post("/expert")
async def submit_expert(body: ExpertRequest):
    q = await questions_repo.get(body.question_id)
    if not q:
        raise not_found(f"Question '{body.question_id}'")
    v1 = await traces_repo.get(body.question_id, 1)
    if not v1:
        raise invalid_transition("Cannot submit an expert answer before a V1 investigation exists.")

    expert = await learning_repo.upsert_expert_answer(
        body.question_id, body.answer.strip(), body.sources_used,
        body.gap_type_hint, body.causal_chain_note,
    )
    try:
        event = await gap_classifier.classify(q["text"], v1, expert)
        heuristic = await heuristics.compile_and_store(q["text"], event, expert.answer)
    except llm.LLMUnavailableError as exc:
        raise llm_unavailable(str(exc))

    await questions_repo.advance_status(body.question_id, "EXPERT_ANSWERED")
    return {
        "expert_answer": expert.model_dump(),
        "learning_event": event.model_dump(),
        "heuristic": heuristic.model_dump(),
    }
