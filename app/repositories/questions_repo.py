"""
Questions repository + the question state machine (Execution PRD section 6.2).

States advance in one direction:
  INGESTED -> V1_READY -> AWAITING_EXPERT -> EXPERT_ANSWERED -> LEARNING_COMPLETE

`advance_status` only ever moves forward (never regresses), so re-running an idempotent step
on an already-advanced question does not reset it. Illegal *jumps* (e.g. running V2 before an
expert answer exists) are blocked in the routers, which return 409 INVALID_STATE_TRANSITION.
"""
from __future__ import annotations

import uuid

from app.repositories.database import db

STATES = ["INGESTED", "V1_READY", "AWAITING_EXPERT", "EXPERT_ANSWERED", "LEARNING_COMPLETE"]
_RANK = {s: i for i, s in enumerate(STATES)}


async def create(text: str, *, is_holdout: bool = False, source: str = "slack_simulation",
                 question_id: str | None = None) -> dict:
    """Insert a question. If an identical text already exists, return it (ingestion dedup)."""
    conn = db()
    async with conn.execute("SELECT * FROM questions WHERE text = ?", (text,)) as cur:
        existing = await cur.fetchone()
    if existing:
        return dict(existing)

    qid = question_id or f"U{uuid.uuid4().hex[:8]}"  # user-injected ids get a 'U' prefix
    await conn.execute(
        "INSERT INTO questions(id, text, source, is_holdout) VALUES(?, ?, ?, ?)",
        (qid, text, source, 1 if is_holdout else 0),
    )
    await conn.commit()
    return await get(qid)


async def get(question_id: str) -> dict | None:
    conn = db()
    async with conn.execute("SELECT * FROM questions WHERE id = ?", (question_id,)) as cur:
        row = await cur.fetchone()
    return dict(row) if row else None


async def list_questions(status: str | None = None, holdout: bool | None = None) -> list[dict]:
    conn = db()
    sql = "SELECT * FROM questions"
    clauses, params = [], []
    if status:
        clauses.append("status = ?")
        params.append(status)
    if holdout is not None:
        clauses.append("is_holdout = ?")
        params.append(1 if holdout else 0)
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY rowid ASC"  # insertion order (Q1..Q8, H1..H5) reads naturally in the feed
    async with conn.execute(sql, params) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def advance_status(question_id: str, to_status: str) -> None:
    """Move forward to `to_status` unless the question is already at or past it."""
    q = await get(question_id)
    if not q:
        return
    if _RANK[to_status] <= _RANK[q["status"]]:
        return  # never regress; idempotent re-runs are a no-op here
    conn = db()
    await conn.execute("UPDATE questions SET status = ? WHERE id = ?", (to_status, question_id))
    await conn.commit()


async def set_status(question_id: str, to_status: str) -> None:
    """Unconditional status set (used by the UI 'open expert form' transition)."""
    conn = db()
    await conn.execute("UPDATE questions SET status = ? WHERE id = ?", (to_status, question_id))
    await conn.commit()
