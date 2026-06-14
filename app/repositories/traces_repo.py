"""
Traces repository.

The upsert is the heart of idempotency (Execution PRD section 9.6, F6/F22): a re-run or a
double-click on /investigate or /v2 UPDATES the existing (question_id, version) row instead of
inserting a duplicate, so metrics can never be skewed by phantom traces. The UNIQUE constraint
is the guard; run_count records how many times the step was run.
"""
from __future__ import annotations

import json
import uuid

from app.models.schemas import InjectedHeuristic, SourceChunk, Trace
from app.repositories.database import db


def _row_to_trace(row) -> Trace:
    injected = json.loads(row["heuristics_injected"]) if row["heuristics_injected"] else None
    return Trace(
        id=row["id"],
        question_id=row["question_id"],
        version=row["version"],
        answer=row["answer"],
        sources_consulted=[SourceChunk(**c) for c in json.loads(row["sources_consulted"])],
        causal_steps=json.loads(row["causal_steps"]),
        assumptions_made=json.loads(row["assumptions_made"]),
        confidence=row["confidence"],
        gaps_acknowledged=json.loads(row["gaps_acknowledged"]),
        heuristics_injected=[InjectedHeuristic(**h) for h in injected] if injected else None,
        retrieval_meta=json.loads(row["retrieval_meta"]),
        response_time_ms=row["response_time_ms"],
        degraded=bool(row["degraded"]),
        run_count=row["run_count"],
    )


async def upsert(
    question_id: str,
    version: int,
    *,
    answer: str,
    sources_consulted: list[SourceChunk],
    causal_steps: list[str],
    assumptions_made: list[str],
    confidence: float,
    gaps_acknowledged: list[str],
    retrieval_meta: dict,
    response_time_ms: int,
    heuristics_injected: list[InjectedHeuristic] | None = None,
    degraded: bool = False,
) -> Trace:
    conn = db()
    new_id = f"T{uuid.uuid4().hex[:10]}"
    await conn.execute(
        """
        INSERT INTO traces(
            id, question_id, version, answer, sources_consulted, causal_steps,
            assumptions_made, confidence, gaps_acknowledged, heuristics_injected,
            retrieval_meta, response_time_ms, degraded
        ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(question_id, version) DO UPDATE SET
            answer              = excluded.answer,
            sources_consulted   = excluded.sources_consulted,
            causal_steps        = excluded.causal_steps,
            assumptions_made    = excluded.assumptions_made,
            confidence          = excluded.confidence,
            gaps_acknowledged   = excluded.gaps_acknowledged,
            heuristics_injected = excluded.heuristics_injected,
            retrieval_meta      = excluded.retrieval_meta,
            response_time_ms    = excluded.response_time_ms,
            degraded            = excluded.degraded,
            run_count           = traces.run_count + 1,
            updated_at          = CURRENT_TIMESTAMP
        """,
        (
            new_id, question_id, version, answer,
            json.dumps([c.model_dump() for c in sources_consulted]),
            json.dumps(causal_steps),
            json.dumps(assumptions_made),
            confidence,
            json.dumps(gaps_acknowledged),
            json.dumps([h.model_dump() for h in heuristics_injected]) if heuristics_injected else None,
            json.dumps(retrieval_meta),
            response_time_ms,
            1 if degraded else 0,
        ),
    )
    await conn.commit()
    return await get(question_id, version)  # type: ignore[return-value]


async def get(question_id: str, version: int) -> Trace | None:
    conn = db()
    async with conn.execute(
        "SELECT * FROM traces WHERE question_id = ? AND version = ?", (question_id, version)
    ) as cur:
        row = await cur.fetchone()
    return _row_to_trace(row) if row else None


async def get_for_question(question_id: str) -> dict[int, Trace]:
    conn = db()
    async with conn.execute(
        "SELECT * FROM traces WHERE question_id = ? ORDER BY version", (question_id,)
    ) as cur:
        rows = await cur.fetchall()
    return {row["version"]: _row_to_trace(row) for row in rows}
