"""
Gap classifier (Execution PRD section 10.2).

Compares the V1 trace to the expert answer and classifies the single most important reasoning
gap. The expert's optional gap_type_hint *overrides* the classifier (so the demo always shows
the intended type regardless of classifier noise -- F24); the classifier's own accuracy is
reported separately as a diagnostic (section 11.8), never used for gating.
"""
from __future__ import annotations

import logging

from app.config import GAP_TYPES
from app.models.schemas import ExpertAnswer, GapClassification, LearningEvent, Trace
from app.repositories import learning_repo
from app.services import llm, prompts

log = logging.getLogger("ore.gap")


async def classify(question_text: str, v1: Trace, expert: ExpertAnswer) -> LearningEvent:
    try:
        result = await llm.complete_structured(
            prompts.GAP_CLASSIFIER_SYSTEM,
            prompts.build_gap_prompt(question_text, v1.answer, expert.answer, expert.sources_used),
            GapClassification,
        )
    except llm.StructuredOutputError:
        log.warning("Gap classifier output invalid for %s; using a degraded classification", v1.question_id)
        result = GapClassification(
            gap_type="MISSING_CAUSAL_LINK",
            description="The classifier could not parse a structured result; defaulting. "
                        "An expert gap-type hint, if provided, overrides this.",
            missing_evidence=[],
            correct_causal_link="",
            classifier_confidence=0.0,
        )

    # Override rule: an explicit expert hint wins (section 10.2).
    overridden = False
    gap_type = result.gap_type
    if expert.gap_type_hint and expert.gap_type_hint in GAP_TYPES:
        if expert.gap_type_hint != gap_type:
            overridden = True
        gap_type = expert.gap_type_hint

    return await learning_repo.upsert_learning_event(
        question_id=v1.question_id,
        gap_type=gap_type,
        gap_type_overridden=overridden,
        description=result.description,
        missing_evidence=result.missing_evidence,
        correct_causal_link=result.correct_causal_link,
        classifier_confidence=result.classifier_confidence,
    )
