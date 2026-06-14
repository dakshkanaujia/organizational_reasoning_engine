"""Question endpoints: list, ingest (Slack simulation), detail, comparison (section 12)."""
from __future__ import annotations

from fastapi import APIRouter, Query

from app.errors import not_found
from app.models.schemas import IngestRequest
from app.repositories import learning_repo, questions_repo, traces_repo
from app.services import comparison, metrics

router = APIRouter(tags=["questions"])


def _summary(q: dict, gap_type: str | None = None) -> dict:
    return {
        "id": q["id"], "text": q["text"], "status": q["status"],
        "is_holdout": bool(q["is_holdout"]), "gap_type": gap_type, "created_at": q["created_at"],
    }


@router.get("/questions")
async def list_questions(status: str | None = Query(None), holdout: bool | None = Query(None)):
    questions = await questions_repo.list_questions(status=status, holdout=holdout)
    out = []
    for q in questions:
        event = await learning_repo.get_learning_event(q["id"])
        out.append(_summary(q, event.gap_type if event else None))
    return out


@router.post("/questions", status_code=201)
async def ingest(body: IngestRequest):
    # Ingestion dedup: identical text returns the existing question (section 12).
    q = await questions_repo.create(body.text.strip())
    event = await learning_repo.get_learning_event(q["id"])
    return _summary(q, event.gap_type if event else None)


@router.get("/questions/{question_id}")
async def detail(question_id: str):
    q = await questions_repo.get(question_id)
    if not q:
        raise not_found(f"Question '{question_id}'")
    traces = await traces_repo.get_for_question(question_id)
    expert = await learning_repo.get_expert_answer(question_id)
    event = await learning_repo.get_learning_event(question_id)
    return {
        "question": _summary(q, event.gap_type if event else None),
        "traces": {str(v): t.model_dump() for v, t in traces.items()},
        "expert_answer": expert.model_dump() if expert else None,
        "learning_event": event.model_dump() if event else None,
        "ground_truth_gap_type": metrics.ground_truth().get(question_id, {}).get("gap_type"),
    }


@router.get("/questions/{question_id}/comparison")
async def question_comparison(question_id: str):
    q = await questions_repo.get(question_id)
    if not q:
        raise not_found(f"Question '{question_id}'")
    return await comparison.build(question_id)
