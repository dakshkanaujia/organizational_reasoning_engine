"""
Heuristic compiler + selection (Execution PRD sections 10.3-10.5, 9.4).

compile_and_store: turn one expert correction into a reusable rule (text + optional
retrieval_hint), embed it, and store it -- unless a near-duplicate already exists (dedup guard,
section 10.4).

select_for_v2: for a V2 run, find the top heuristics for the question and keep only those above
the similarity gate (section 9.4). This gate is what stops a heuristic from firing on an
unrelated question, and what lets a Q1 rule legitimately fire on Q7 (the transfer, section 10.5).
"""
from __future__ import annotations

import logging

from app.config import settings
from app.models.schemas import Heuristic, HeuristicCompilation, LearningEvent
from app.repositories import heuristics_repo
from app.services import chroma_store, embeddings, llm, prompts

log = logging.getLogger("ore.heuristics")


async def compile_and_store(question_text: str, event: LearningEvent,
                            expert_answer: str) -> Heuristic:
    """Compile a heuristic from a learning event and store it (with dedup)."""
    try:
        compiled = await llm.complete_structured(
            prompts.HEURISTIC_COMPILER_SYSTEM,
            prompts.build_compiler_prompt(question_text, event.gap_type, event.description, expert_answer),
            HeuristicCompilation,
        )
    except llm.StructuredOutputError:
        # Degraded fallback: a plain rule from the gap description, prompt-only (no hint).
        log.warning("Compiler output invalid; using a fallback heuristic for %s", event.question_id)
        compiled = HeuristicCompilation(
            heuristic_text=(
                f"When a question resembles '{question_text}', address the "
                f"{event.gap_type} gap: {event.description}"
            ),
            trigger_pattern=question_text,
            retrieval_hint=None,
        )

    # We index the heuristic by its TRIGGER PATTERN, not the rule text. Why: under MiniLM the
    # abstract rule text ("align git commit dates with Slack threads...") embeds far from any
    # real question, so matching the rule text to a new question barely works (Q7 scored 0.22).
    # The trigger pattern is phrased as "the kind of question this applies to", which a similar
    # future question matches well (Q7 -> the deploy-delay trigger scores ~0.42). This is the
    # mechanism that makes the Q1 -> Q7 transfer real. (Resolves a defect in the spec's
    # "embed heuristic_text" approach, found during implementation.)
    trigger = compiled.trigger_pattern or compiled.heuristic_text
    vector = embeddings.embed_one(trigger)

    # Dedup guard: if an existing heuristic is near-identical, reuse it (section 10.4).
    existing = chroma_store.query("heuristics", vector, n_results=1)
    if existing and existing[0]["similarity"] >= settings.heuristic_dedup_threshold:
        dup = await heuristics_repo.get(existing[0]["metadata"]["heuristic_id"])
        if dup:
            log.info("Near-duplicate heuristic (sim=%.2f); reusing %s", existing[0]["similarity"], dup.id)
            return dup

    heuristic = await heuristics_repo.create(
        text=compiled.heuristic_text,
        retrieval_hint=compiled.retrieval_hint,
        gap_type=event.gap_type,
        source_question_id=event.question_id,
        learning_event_id=event.id,
        embedding_id="",  # filled below with the heuristic's own id
    )
    chroma_store.add(
        "heuristics",
        ids=[heuristic.id],
        embeddings=[vector],
        documents=[compiled.heuristic_text],
        metadatas=[{
            "heuristic_id": heuristic.id,
            "gap_type": event.gap_type,
            "source_question_id": event.question_id,
        }],
    )
    return heuristic


async def select_for_v2(question_text: str) -> list[tuple[Heuristic, float]]:
    """Return gated (heuristic, similarity) pairs for a V2 run, best first."""
    vector = embeddings.embed_one(question_text)
    hits = chroma_store.query("heuristics", vector, n_results=3)
    selected: list[tuple[Heuristic, float]] = []
    for hit in hits:
        if hit["similarity"] < settings.heuristic_sim_threshold:
            continue  # below the gate -> not applied, not counted (fixes F21)
        heuristic = await heuristics_repo.get(hit["metadata"]["heuristic_id"])
        if heuristic:
            selected.append((heuristic, round(hit["similarity"], 4)))
    return selected
