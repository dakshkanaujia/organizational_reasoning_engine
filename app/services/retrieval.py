"""
Retrieval service (Execution PRD sections 9.2-9.4).

V1: embed the question, take cosine top-3 from each of the 4 source collections, cap at 12
chunks. V2 passes per-source `boosts` (raised top-k for sources a heuristic wants emphasised),
and the caller may expand the query text with the heuristic's terms before calling here.

A token-budget guard (section 9.3) truncates excerpts and drops the lowest-similarity chunks if
the assembled context would be too large, protecting both the model window and latency.
"""
from __future__ import annotations

from app.config import SOURCE_TYPES, settings
from app.models.schemas import SourceChunk
from app.services import chroma_store, embeddings


def _approx_tokens(text: str) -> int:
    # Cheap, explainable heuristic: ~4 characters per token.
    return max(1, len(text) // 4)


def retrieve(query_text: str, boosts: dict[str, int] | None = None, base_k: int | None = None) -> tuple[list[SourceChunk], dict]:
    """Retrieve evidence across all sources. Returns (chunks, retrieval_meta)."""
    boosts = boosts or {}
    base_k = base_k if base_k is not None else settings.v1_top_k
    query_vec = embeddings.embed_one(query_text)

    chunks: list[SourceChunk] = []
    for source in SOURCE_TYPES:
        k = boosts.get(source, base_k)
        for hit in chroma_store.query(source, query_vec, k):
            meta = hit["metadata"]
            chunks.append(SourceChunk(
                source_type=meta.get("source_type", source),
                document_id=meta.get("document_id", hit["id"]),
                chunk_index=int(meta.get("chunk_index", 0)),
                excerpt=hit["document"],
                similarity=round(hit["similarity"], 4),
            ))

    chunks = _dedupe_by_document(chunks)
    chunks.sort(key=lambda c: c.similarity, reverse=True)
    chunks = chunks[: settings.max_chunks]
    chunks, dropped = _enforce_token_budget(chunks)

    meta = {
        "boosted_sources": boosts,
        "total_chunks": len(chunks),
        "dropped_for_budget": dropped,
    }
    return chunks, meta


def _dedupe_by_document(chunks: list[SourceChunk]) -> list[SourceChunk]:
    """Keep the highest-similarity chunk per document_id (V2 boosts can re-surface a doc)."""
    best: dict[str, SourceChunk] = {}
    for c in chunks:
        if c.document_id not in best or c.similarity > best[c.document_id].similarity:
            best[c.document_id] = c
    return list(best.values())


def _enforce_token_budget(chunks: list[SourceChunk]) -> tuple[list[SourceChunk], int]:
    """Truncate excerpts, then drop lowest-similarity chunks until under the token budget."""
    for c in chunks:
        if len(c.excerpt) > settings.excerpt_char_limit:
            c.excerpt = c.excerpt[: settings.excerpt_char_limit] + "..."

    # chunks arrive sorted high->low similarity; drop from the tail if over budget.
    ordered = list(chunks)
    dropped = 0
    while ordered and sum(_approx_tokens(c.excerpt) for c in ordered) > settings.context_token_budget:
        ordered.pop()  # drop the lowest-similarity chunk
        dropped += 1
    return ordered, dropped
