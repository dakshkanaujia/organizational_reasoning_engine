"""
Reasoning pipeline (Execution PRD section 9.8) -- the heart of the system.

investigate(question_id, version):
  V1 = plain retrieval + reasoning (no heuristics).
  V2 = select gated heuristics -> let them expand the query / boost sources -> retrieve ->
       inject their text into the prompt -> reason -> record which heuristics fired.

The same function handles both versions; `version` is the only switch. It is idempotent: the
trace is upserted by (question_id, version), so a re-run replaces rather than duplicates
(section 9.6). A model formatting failure degrades to an honest trace instead of a 500 (9.5).
"""
from __future__ import annotations

import logging
from time import monotonic

from app.config import settings
from app.models.schemas import InjectedHeuristic, ReasoningTrace, Trace
from app.repositories import heuristics_repo, questions_repo, traces_repo
from app.services import heuristics, llm, prompts, retrieval

log = logging.getLogger("ore.pipeline")


def _degraded_trace() -> tuple[ReasoningTrace, bool]:
    """The honest fallback when the model can't produce a valid trace (section 9.5 / 15.3)."""
    return ReasoningTrace(
        answer="The system could not produce a structured answer for this question.",
        sources_consulted=[],
        causal_steps=[],
        assumptions_made=[],
        confidence=0.0,
        gaps_acknowledged=["Could not parse a valid reasoning trace from the model."],
    ), True


async def investigate(question_id: str, version: int) -> Trace:
    q = await questions_repo.get(question_id)
    if not q:
        raise KeyError(question_id)

    t0 = monotonic()
    query_text = q["text"]
    boosts: dict[str, int] = {}
    expanded: list[str] = []
    injected: list[tuple] = []

    # --- V2 only: pull gated heuristics and let them shape retrieval (section 9.4) ---
    if version == 2:
        injected = await heuristics.select_for_v2(q["text"])
        for heuristic, _sim in injected:
            hint = heuristic.retrieval_hint
            if not hint:
                continue
            expanded += hint.expand_terms
            for source in hint.boost_sources:
                boosts[source] = max(boosts.get(source, settings.v1_top_k), hint.min_per_boosted_source)
        if expanded:
            query_text = q["text"] + " " + " ".join(sorted(set(expanded)))

    # --- Retrieval ---
    r0 = monotonic()
    base_k = settings.v2_top_k if version == 2 else settings.v1_top_k
    chunks, retrieval_meta = retrieval.retrieve(query_text, boosts, base_k=base_k)
    retrieval_meta["expanded_terms"] = sorted(set(expanded))
    log.info("%s retrieve %dms (%d chunks)", question_id, int((monotonic() - r0) * 1000), len(chunks))

    # --- Reason ---
    injected_texts = [h.text for h, _ in injected]
    prompt = prompts.build_investigation_prompt(q["text"], chunks, injected_texts)
    l0 = monotonic()
    try:
        parsed = await llm.complete_structured(prompts.INVESTIGATION_SYSTEM, prompt, ReasoningTrace)
        degraded = False
    except llm.StructuredOutputError:
        parsed, degraded = _degraded_trace()
    log.info("%s llm_call %dms (degraded=%s)", question_id, int((monotonic() - l0) * 1000), degraded)

    elapsed = int((monotonic() - t0) * 1000)
    injected_models = (
        [InjectedHeuristic(heuristic_id=h.id, text=h.text, similarity=sim) for h, sim in injected]
        if version == 2 else None
    )

    # --- Persist (idempotent upsert) ---
    # sources_consulted is the *retrieved* evidence (authoritative), not the model's self-report,
    # so evidence-coverage measures what retrieval actually surfaced (section 11.4).
    stored = await traces_repo.upsert(
        question_id, version,
        answer=parsed.answer,
        sources_consulted=chunks,
        causal_steps=parsed.causal_steps,
        assumptions_made=parsed.assumptions_made,
        confidence=parsed.confidence,
        gaps_acknowledged=parsed.gaps_acknowledged,
        retrieval_meta=retrieval_meta,
        response_time_ms=elapsed,
        heuristics_injected=injected_models,
        degraded=degraded,
    )

    # --- Record heuristic firings (V2) ---
    if version == 2:
        for heuristic, sim in injected:
            await heuristics_repo.bump_usage(heuristic.id)
            await heuristics_repo.record_firing(heuristic.id, question_id, stored.id, sim)

    await questions_repo.advance_status(question_id, "V1_READY" if version == 1 else "LEARNING_COMPLETE")
    return stored
