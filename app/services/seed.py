"""
Seed service: load /data into SQLite + ChromaDB (Execution PRD sections 8, 18.3).

Runs on first boot (idempotent). It (1) validates the dataset and aborts on any integrity
problem -- fail fast, never serve a broken corpus (section 15.4); (2) inserts the 13 questions
in INGESTED state; (3) embeds and indexes every source document into its Chroma collection.

Questions start INGESTED rather than pre-investigated: the demo runs the learning loop live,
and not calling the LLM at boot keeps startup fast and offline-safe. The dashboard handles the
empty baseline gracefully.
"""
from __future__ import annotations

import json
import logging

from app.config import settings
from app.repositories import database, questions_repo
from app.services import chroma_store, embeddings
from scripts.validate_dataset import main as validate_main

log = logging.getLogger("ore.seed")

DATASET_VERSION = "v1-northwind"


def _chunk_text(prefix: str, body: str) -> str:
    """The embedding-text template, kept identical between seed and (document) indexing."""
    return f"{prefix}: {body}".strip()


def _load(name: str):
    return json.loads((settings.data_dir / name).read_text())


def _index_issue_tracker() -> tuple[list, list, list]:
    ids, docs, metas = [], [], []
    for t in _load("issue_tracker.json"):
        doc_id = f"issue_tracker/{t['id']}"
        text = _chunk_text(
            f"[issue_tracker] {t['id']} {t['title']}",
            f"{t['description']} (status={t['status']}, sprint={t['sprint']}, "
            f"service={t['service']}, assignee={t['assignee']}, created={t['created']})",
        )
        ids.append(doc_id)
        docs.append(text)
        metas.append({"source_type": "issue_tracker", "document_id": doc_id, "chunk_index": 0})
    return ids, docs, metas


def _index_slack() -> tuple[list, list, list]:
    ids, docs, metas = [], [], []
    for m in _load("slack_archive.json"):
        doc_id = f"slack/{m['id']}"
        text = _chunk_text(f"[slack] {m['channel']} {m['user']}", m["text"])
        ids.append(doc_id)
        docs.append(text)
        metas.append({
            "source_type": "slack", "document_id": doc_id, "chunk_index": 0,
            "channel": m["channel"], "ts": m["ts"], "thread_id": m.get("thread_id", ""),
        })
    return ids, docs, metas


def _index_git_log() -> tuple[list, list, list]:
    ids, docs, metas = [], [], []
    for c in _load("git_log.json"):
        doc_id = f"git_log/{c['sha']}"
        text = _chunk_text(f"[git_log] {c['sha']} {c['date']} {c['service']}", c["message"])
        ids.append(doc_id)
        docs.append(text)
        metas.append({
            "source_type": "git_log", "document_id": doc_id, "chunk_index": 0,
            "commit_sha": c["sha"], "date": c["date"],
        })
    return ids, docs, metas


def _index_wiki() -> tuple[list, list, list]:
    """Wiki is chunked per paragraph (Execution PRD section 7.2)."""
    ids, docs, metas = [], [], []
    for path in sorted((settings.data_dir / "wiki").glob("*.md")):
        doc_id = f"wiki/{path.stem}"
        raw = path.read_text()
        title = raw.splitlines()[0].lstrip("# ").strip() if raw else path.stem
        paragraphs = [p.strip() for p in raw.split("\n\n") if p.strip()]
        for idx, para in enumerate(paragraphs):
            ids.append(f"{doc_id}#{idx}")
            docs.append(_chunk_text(f"[wiki] {title}", para))
            metas.append({
                "source_type": "wiki", "document_id": doc_id, "chunk_index": idx,
                "doc_title": title,
            })
    return ids, docs, metas


def _index_source(source_type: str, builder) -> int:
    ids, docs, metas = builder()
    vectors = embeddings.embed(docs)
    chroma_store.add(source_type, ids, vectors, docs, metas)
    return len(ids)


async def seed_if_needed() -> str:
    """Seed questions + index the corpus if not already done. Returns the dataset version."""
    # 1. Integrity gate (section 8.7 / 15.4).
    if validate_main() != 0:
        raise RuntimeError("Dataset validation failed; refusing to seed a broken corpus.")

    # 2. Questions (skip if already present).
    if await database.is_empty():
        for q in _load("questions.json"):
            await questions_repo.create(
                q["text"], is_holdout=q.get("is_holdout", False), question_id=q["id"]
            )
        log.info("Seeded %d questions.", len(_load("questions.json")))

    # 3. Corpus index (skip if Chroma already holds data).
    if not chroma_store.is_indexed():
        total = 0
        total += _index_source("issue_tracker", _index_issue_tracker)
        total += _index_source("slack", _index_slack)
        total += _index_source("git_log", _index_git_log)
        total += _index_source("wiki", _index_wiki)
        log.info("Indexed %d corpus chunks into ChromaDB.", total)

    await database.set_meta("dataset_version", DATASET_VERSION)
    return DATASET_VERSION
