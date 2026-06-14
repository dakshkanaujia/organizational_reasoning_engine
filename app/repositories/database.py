"""
SQLite connection + schema (Execution PRD section 7.1).

One shared aiosqlite connection for the whole app. That is correct here because the demo is
single-user and sequential (ADR-007): there is no concurrency to coordinate, so we skip WAL,
connection pools, and locks -- none of which the demo exercises and all of which would be
machinery to explain for no benefit.

Idempotency (no duplicate traces from a double-click) comes from UNIQUE constraints plus
INSERT ... ON CONFLICT DO UPDATE in the repositories, not from locking.
"""
from __future__ import annotations

import aiosqlite

from app.config import settings

# The full schema. CREATE IF NOT EXISTS makes startup idempotent (section 18.3).
# Note: no `event_log` table and no WAL pragma -- intentionally dropped (section 2.4 / ADR-007).
SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS meta (
  key   TEXT PRIMARY KEY,
  value TEXT
);

CREATE TABLE IF NOT EXISTS questions (
  id            TEXT PRIMARY KEY,
  text          TEXT NOT NULL,
  source        TEXT NOT NULL DEFAULT 'slack_simulation',
  is_holdout    INTEGER NOT NULL DEFAULT 0,
  status        TEXT NOT NULL DEFAULT 'INGESTED'
                CHECK (status IN ('INGESTED','V1_READY','AWAITING_EXPERT',
                                  'EXPERT_ANSWERED','LEARNING_COMPLETE')),
  created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS traces (
  id                  TEXT PRIMARY KEY,
  question_id         TEXT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
  version             INTEGER NOT NULL CHECK (version IN (1,2)),
  answer              TEXT NOT NULL,
  sources_consulted   TEXT NOT NULL,
  causal_steps        TEXT NOT NULL,
  assumptions_made    TEXT NOT NULL,
  confidence          REAL NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
  gaps_acknowledged   TEXT NOT NULL,
  heuristics_injected TEXT,
  retrieval_meta      TEXT NOT NULL,
  response_time_ms    INTEGER NOT NULL,
  degraded            INTEGER NOT NULL DEFAULT 0,
  run_count           INTEGER NOT NULL DEFAULT 1,
  created_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (question_id, version)
);

CREATE TABLE IF NOT EXISTS expert_answers (
  id                TEXT PRIMARY KEY,
  question_id       TEXT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
  answer            TEXT NOT NULL,
  sources_used      TEXT,
  gap_type_hint     TEXT,
  causal_chain_note TEXT,
  created_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (question_id)
);

CREATE TABLE IF NOT EXISTS learning_events (
  id                    TEXT PRIMARY KEY,
  question_id           TEXT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
  gap_type              TEXT NOT NULL,
  gap_type_overridden   INTEGER NOT NULL DEFAULT 0,
  description           TEXT NOT NULL,
  missing_evidence      TEXT,
  correct_causal_link   TEXT,
  classifier_confidence REAL,
  created_at            TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (question_id)
);

CREATE TABLE IF NOT EXISTS heuristics (
  id                 TEXT PRIMARY KEY,
  text               TEXT NOT NULL,
  retrieval_hint     TEXT,
  gap_type           TEXT NOT NULL,
  source_question_id TEXT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
  learning_event_id  TEXT NOT NULL REFERENCES learning_events(id) ON DELETE CASCADE,
  embedding_id       TEXT NOT NULL,
  usage_count        INTEGER NOT NULL DEFAULT 0,
  last_used_at       TIMESTAMP,
  created_at         TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS heuristic_firings (
  id            TEXT PRIMARY KEY,
  heuristic_id  TEXT NOT NULL REFERENCES heuristics(id) ON DELETE CASCADE,
  question_id   TEXT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
  trace_id      TEXT NOT NULL REFERENCES traces(id) ON DELETE CASCADE,
  similarity    REAL NOT NULL,
  improved      INTEGER,
  created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS metrics_snapshots (
  id                      TEXT PRIMARY KEY,
  snapshot_at             TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  avg_similarity          REAL,
  avg_root_cause_accuracy REAL,
  avg_evidence_coverage   REAL,
  avg_improvement_pct     REAL,
  avg_response_time_ms    INTEGER,
  question_count          INTEGER,
  scored_question_count   INTEGER,
  test_scenario_coverage  REAL
);

CREATE INDEX IF NOT EXISTS idx_traces_q         ON traces(question_id);
CREATE INDEX IF NOT EXISTS idx_le_q             ON learning_events(question_id);
CREATE INDEX IF NOT EXISTS idx_heur_gap         ON heuristics(gap_type);
CREATE INDEX IF NOT EXISTS idx_firings_heur     ON heuristic_firings(heuristic_id);
CREATE INDEX IF NOT EXISTS idx_questions_status ON questions(status);
"""

SCHEMA_VERSION = "1"

# Module-level shared connection, opened once at startup.
_conn: aiosqlite.Connection | None = None


async def connect() -> aiosqlite.Connection:
    """Open the shared connection (creating the parent dir) and initialise the schema."""
    global _conn
    if _conn is not None:
        return _conn
    settings.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
    _conn = await aiosqlite.connect(settings.sqlite_path)
    _conn.row_factory = aiosqlite.Row
    await _conn.executescript(SCHEMA_SQL)
    await _conn.execute(
        "INSERT INTO meta(key, value) VALUES('schema_version', ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (SCHEMA_VERSION,),
    )
    await _conn.commit()
    return _conn


def db() -> aiosqlite.Connection:
    """Return the open connection. Call connect() once at startup before using this."""
    if _conn is None:
        raise RuntimeError("Database not connected. Call connect() at startup.")
    return _conn


async def close() -> None:
    global _conn
    if _conn is not None:
        await _conn.close()
        _conn = None


async def set_meta(key: str, value: str) -> None:
    conn = db()
    await conn.execute(
        "INSERT INTO meta(key, value) VALUES(?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )
    await conn.commit()


async def get_meta(key: str) -> str | None:
    conn = db()
    async with conn.execute("SELECT value FROM meta WHERE key = ?", (key,)) as cur:
        row = await cur.fetchone()
    return row["value"] if row else None


async def is_empty() -> bool:
    """True if no questions are seeded yet (used to decide whether to seed at startup)."""
    conn = db()
    async with conn.execute("SELECT COUNT(*) AS n FROM questions") as cur:
        row = await cur.fetchone()
    return (row["n"] if row else 0) == 0
