"""Metrics snapshots (point-in-time aggregates for the dashboard trend lines, section 11.9)."""
from __future__ import annotations

import uuid

from app.repositories.database import db


async def insert_snapshot(values: dict) -> None:
    conn = db()
    sid = f"S{uuid.uuid4().hex[:10]}"
    await conn.execute(
        """
        INSERT INTO metrics_snapshots(
            id, avg_similarity, avg_root_cause_accuracy, avg_evidence_coverage,
            avg_improvement_pct, avg_response_time_ms, question_count,
            scored_question_count, test_scenario_coverage
        ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            sid,
            values.get("avg_similarity"),
            values.get("avg_root_cause_accuracy"),
            values.get("avg_evidence_coverage"),
            values.get("avg_improvement_pct"),
            values.get("avg_response_time_ms"),
            values.get("question_count"),
            values.get("scored_question_count"),
            values.get("test_scenario_coverage"),
        ),
    )
    await conn.commit()


async def list_snapshots() -> list[dict]:
    conn = db()
    async with conn.execute(
        "SELECT * FROM metrics_snapshots ORDER BY snapshot_at ASC"
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]
