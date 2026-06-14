"""
Heuristics + firing audit.

`heuristics` is the product: the growing library of org-specific inference rules.
`heuristic_firings` is the demo's evidence that a rule learned on one question helped another
(Execution PRD section 10.5). usage_count is bumped only when a heuristic is actually injected
(gated + applied) -- never on a mere retrieval (F21).
"""
from __future__ import annotations

import json
import uuid

from app.models.schemas import Heuristic, RetrievalHint
from app.repositories.database import db


def _row_to_heuristic(row) -> Heuristic:
    hint = json.loads(row["retrieval_hint"]) if row["retrieval_hint"] else None
    return Heuristic(
        id=row["id"],
        text=row["text"],
        retrieval_hint=RetrievalHint(**hint) if hint else None,
        gap_type=row["gap_type"],
        source_question_id=row["source_question_id"],
        usage_count=row["usage_count"],
        last_used_at=row["last_used_at"],
        created_at=row["created_at"],
    )


async def create(
    text: str,
    retrieval_hint: RetrievalHint | None,
    gap_type: str,
    source_question_id: str,
    learning_event_id: str,
    embedding_id: str,
) -> Heuristic:
    conn = db()
    hid = f"H{uuid.uuid4().hex[:10]}"
    await conn.execute(
        """
        INSERT INTO heuristics(id, text, retrieval_hint, gap_type, source_question_id,
                               learning_event_id, embedding_id)
        VALUES(?, ?, ?, ?, ?, ?, ?)
        """,
        (
            hid, text,
            json.dumps(retrieval_hint.model_dump()) if retrieval_hint else None,
            gap_type, source_question_id, learning_event_id, embedding_id,
        ),
    )
    await conn.commit()
    return await get(hid)  # type: ignore[return-value]


async def get(heuristic_id: str) -> Heuristic | None:
    conn = db()
    async with conn.execute("SELECT * FROM heuristics WHERE id = ?", (heuristic_id,)) as cur:
        row = await cur.fetchone()
    return _row_to_heuristic(row) if row else None


async def list_heuristics(q: str | None = None, gap_type: str | None = None,
                          sort: str = "recent") -> list[Heuristic]:
    conn = db()
    sql = "SELECT * FROM heuristics"
    clauses, params = [], []
    if gap_type:
        clauses.append("gap_type = ?")
        params.append(gap_type)
    if q:
        clauses.append("text LIKE ?")
        params.append(f"%{q}%")
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    order = {
        "recent": "created_at DESC",
        "usage": "usage_count DESC",
        "last_used": "last_used_at DESC",
    }.get(sort, "created_at DESC")
    sql += f" ORDER BY {order}"
    async with conn.execute(sql, params) as cur:
        rows = await cur.fetchall()
    return [_row_to_heuristic(r) for r in rows]


async def count() -> int:
    conn = db()
    async with conn.execute("SELECT COUNT(*) AS n FROM heuristics") as cur:
        row = await cur.fetchone()
    return row["n"] if row else 0


async def bump_usage(heuristic_id: str) -> None:
    conn = db()
    await conn.execute(
        "UPDATE heuristics SET usage_count = usage_count + 1, last_used_at = CURRENT_TIMESTAMP "
        "WHERE id = ?",
        (heuristic_id,),
    )
    await conn.commit()


async def record_firing(heuristic_id: str, question_id: str, trace_id: str,
                        similarity: float) -> str:
    conn = db()
    fid = f"F{uuid.uuid4().hex[:10]}"
    await conn.execute(
        "INSERT INTO heuristic_firings(id, heuristic_id, question_id, trace_id, similarity) "
        "VALUES(?, ?, ?, ?, ?)",
        (fid, heuristic_id, question_id, trace_id, similarity),
    )
    await conn.commit()
    return fid


async def set_firing_improved(question_id: str, improved: bool) -> None:
    """After V2 is scored, mark whether the firing(s) on this question improved it (section 11.5)."""
    conn = db()
    await conn.execute(
        "UPDATE heuristic_firings SET improved = ? WHERE question_id = ?",
        (1 if improved else 0, question_id),
    )
    await conn.commit()


async def get_firings(heuristic_id: str) -> list[dict]:
    conn = db()
    async with conn.execute(
        "SELECT * FROM heuristic_firings WHERE heuristic_id = ? ORDER BY created_at DESC",
        (heuristic_id,),
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def created_timeline() -> list[str]:
    """Return heuristic created_at timestamps in order (for the dashboard area chart)."""
    conn = db()
    async with conn.execute("SELECT created_at FROM heuristics ORDER BY created_at ASC") as cur:
        rows = await cur.fetchall()
    return [r["created_at"] for r in rows]
