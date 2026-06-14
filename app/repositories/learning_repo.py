"""
Expert answers + learning events (the typed gap between V1 and the expert).

Both upsert by question_id (one canonical expert answer and one learning event per question),
so re-submitting an expert answer refines rather than duplicates.
"""
from __future__ import annotations

import json
import uuid

from app.models.schemas import ExpertAnswer, LearningEvent
from app.repositories.database import db


async def upsert_expert_answer(
    question_id: str,
    answer: str,
    sources_used: list[str],
    gap_type_hint: str | None,
    causal_chain_note: str | None,
) -> ExpertAnswer:
    conn = db()
    new_id = f"E{uuid.uuid4().hex[:10]}"
    await conn.execute(
        """
        INSERT INTO expert_answers(id, question_id, answer, sources_used, gap_type_hint, causal_chain_note)
        VALUES(?, ?, ?, ?, ?, ?)
        ON CONFLICT(question_id) DO UPDATE SET
            answer            = excluded.answer,
            sources_used      = excluded.sources_used,
            gap_type_hint     = excluded.gap_type_hint,
            causal_chain_note = excluded.causal_chain_note
        """,
        (new_id, question_id, answer, json.dumps(sources_used), gap_type_hint, causal_chain_note),
    )
    await conn.commit()
    return await get_expert_answer(question_id)  # type: ignore[return-value]


async def get_expert_answer(question_id: str) -> ExpertAnswer | None:
    conn = db()
    async with conn.execute(
        "SELECT * FROM expert_answers WHERE question_id = ?", (question_id,)
    ) as cur:
        row = await cur.fetchone()
    if not row:
        return None
    return ExpertAnswer(
        id=row["id"],
        question_id=row["question_id"],
        answer=row["answer"],
        sources_used=json.loads(row["sources_used"]) if row["sources_used"] else [],
        gap_type_hint=row["gap_type_hint"],
        causal_chain_note=row["causal_chain_note"],
    )


async def upsert_learning_event(
    question_id: str,
    gap_type: str,
    gap_type_overridden: bool,
    description: str,
    missing_evidence: list[str],
    correct_causal_link: str | None,
    classifier_confidence: float | None,
) -> LearningEvent:
    conn = db()
    new_id = f"L{uuid.uuid4().hex[:10]}"
    await conn.execute(
        """
        INSERT INTO learning_events(
            id, question_id, gap_type, gap_type_overridden, description,
            missing_evidence, correct_causal_link, classifier_confidence
        ) VALUES(?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(question_id) DO UPDATE SET
            gap_type              = excluded.gap_type,
            gap_type_overridden   = excluded.gap_type_overridden,
            description           = excluded.description,
            missing_evidence      = excluded.missing_evidence,
            correct_causal_link   = excluded.correct_causal_link,
            classifier_confidence = excluded.classifier_confidence
        """,
        (
            new_id, question_id, gap_type, 1 if gap_type_overridden else 0, description,
            json.dumps(missing_evidence), correct_causal_link, classifier_confidence,
        ),
    )
    await conn.commit()
    return await get_learning_event(question_id)  # type: ignore[return-value]


async def get_learning_event(question_id: str) -> LearningEvent | None:
    conn = db()
    async with conn.execute(
        "SELECT * FROM learning_events WHERE question_id = ?", (question_id,)
    ) as cur:
        row = await cur.fetchone()
    if not row:
        return None
    return LearningEvent(
        id=row["id"],
        question_id=row["question_id"],
        gap_type=row["gap_type"],
        gap_type_overridden=bool(row["gap_type_overridden"]),
        description=row["description"],
        missing_evidence=json.loads(row["missing_evidence"]) if row["missing_evidence"] else [],
        correct_causal_link=row["correct_causal_link"],
        classifier_confidence=row["classifier_confidence"],
    )
