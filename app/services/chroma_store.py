"""
ChromaDB vector store (embedded PersistentClient -- ADR-005).

Five collections (Execution PRD section 7.2): one per source type plus `heuristics`. We pass
our own pre-computed embeddings (from embeddings.py) so the same model is used everywhere and
there is no hidden default embedder. Distance is cosine; we expose similarity = 1 - distance.
"""
from __future__ import annotations

import shutil
from typing import Optional

import chromadb

from app.config import SOURCE_TYPES, settings

_client: Optional[chromadb.ClientAPI] = None


def client() -> chromadb.ClientAPI:
    global _client
    if _client is None:
        settings.chroma_path.mkdir(parents=True, exist_ok=True)
        # anonymized_telemetry=False keeps the console clean (the telemetry client is noisy
        # and adds nothing for a local single-user app).
        _client = chromadb.PersistentClient(
            path=str(settings.chroma_path),
            settings=chromadb.Settings(anonymized_telemetry=False),
        )
    return _client


def _collection(name: str):
    # cosine space matches our normalised embeddings.
    return client().get_or_create_collection(name=name, metadata={"hnsw:space": "cosine"})


def collection_name(source_type: str) -> str:
    return "heuristics" if source_type == "heuristics" else f"{source_type}_chunks"


def add(source_type: str, ids: list[str], embeddings: list[list[float]],
        documents: list[str], metadatas: list[dict]) -> None:
    if not ids:
        return
    _collection(collection_name(source_type)).add(
        ids=ids, embeddings=embeddings, documents=documents, metadatas=metadatas
    )


def query(source_type: str, query_embedding: list[float], n_results: int,
          where: dict | None = None) -> list[dict]:
    """Return up to n_results hits as plain dicts with a cosine similarity in [0, 1]."""
    coll = _collection(collection_name(source_type))
    count = coll.count()
    if count == 0:
        return []
    res = coll.query(
        query_embeddings=[query_embedding],
        n_results=min(n_results, count),
        where=where,
    )
    hits: list[dict] = []
    ids = res["ids"][0]
    docs = res["documents"][0]
    metas = res["metadatas"][0]
    dists = res["distances"][0]
    for cid, doc, meta, dist in zip(ids, docs, metas, dists):
        hits.append({
            "id": cid,
            "document": doc,
            "metadata": meta or {},
            "similarity": max(0.0, 1.0 - float(dist)),  # cosine distance -> similarity
        })
    return hits


def reset_all() -> None:
    """Delete the entire persisted store (used by /admin/reset and re-seed -- section 14.4)."""
    global _client
    _client = None
    if settings.chroma_path.exists():
        shutil.rmtree(settings.chroma_path)


def is_indexed() -> bool:
    """True if the source collections already hold data (so we can skip re-indexing)."""
    try:
        return _collection(collection_name(SOURCE_TYPES[0])).count() > 0
    except Exception:
        return False
