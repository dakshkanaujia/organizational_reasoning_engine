"""
Pydantic models.

These are the *only* schema validation in the codebase (Execution PRD section 2.4). They do
two jobs at once:
  1. Validate the JSON the LLM returns, so a malformed reply is caught and repaired (section 9.5).
  2. Document, in code, the exact shape of a ReasoningTrace / LearningEvent / Heuristic.

Read this file top to bottom and you know every data shape the system passes around.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

GapType = Literal[
    "MISSING_SOURCE",
    "MISSING_CAUSAL_LINK",
    "WRONG_SCOPE",
    "WRONG_CAUSATION",
    "MISSING_CROSS_SOURCE",
]


# --------------------------------------------------------------------------- #
# Retrieval
# --------------------------------------------------------------------------- #
class SourceChunk(BaseModel):
    """One retrieved piece of evidence. This is what 'sources_consulted' actually holds."""

    source_type: str
    document_id: str
    chunk_index: int = 0
    excerpt: str
    similarity: float = 0.0


class RetrievalHint(BaseModel):
    """How a heuristic changes V2 retrieval (Execution PRD ADR-001)."""

    boost_sources: list[str] = Field(default_factory=list)
    expand_terms: list[str] = Field(default_factory=list)
    min_per_boosted_source: int = 5


# --------------------------------------------------------------------------- #
# LLM outputs (parsed + validated; the model must return exactly these shapes)
# --------------------------------------------------------------------------- #
class ReasoningTrace(BaseModel):
    """The structured answer the investigation LLM must return (section 9.5, appendix A.4)."""

    answer: str
    sources_consulted: list[str] = Field(default_factory=list)  # document ids the model cites
    causal_steps: list[str] = Field(default_factory=list)
    assumptions_made: list[str] = Field(default_factory=list)
    confidence: float = 0.5
    gaps_acknowledged: list[str] = Field(default_factory=list)

    @field_validator("confidence")
    @classmethod
    def _clamp_confidence(cls, v: float) -> float:
        # Confidence is self-reported (section 11.7); clamp defensively to [0, 1].
        return max(0.0, min(1.0, float(v)))


class GapClassification(BaseModel):
    """Output of the gap classifier (section 10.2, appendix A.5)."""

    gap_type: GapType
    description: str
    missing_evidence: list[str] = Field(default_factory=list)
    correct_causal_link: str = ""
    classifier_confidence: float = 0.5

    @field_validator("classifier_confidence")
    @classmethod
    def _clamp(cls, v: float) -> float:
        return max(0.0, min(1.0, float(v)))


class HeuristicCompilation(BaseModel):
    """Output of the heuristic compiler (section 10.3, appendix A.6)."""

    heuristic_text: str
    # A generalized description of the *kind of question* this rule applies to. We index the
    # heuristic by this (not the rule text) so a future question matches it by similarity. This
    # is what makes transfer work under MiniLM -- see the note in heuristics.py.
    trigger_pattern: Optional[str] = None
    retrieval_hint: Optional[RetrievalHint] = None


# --------------------------------------------------------------------------- #
# Stored / returned domain objects
# --------------------------------------------------------------------------- #
class InjectedHeuristic(BaseModel):
    heuristic_id: str
    text: str
    similarity: float


class Trace(BaseModel):
    """A persisted V1 or V2 investigation result."""

    id: str
    question_id: str
    version: int
    answer: str
    sources_consulted: list[SourceChunk] = Field(default_factory=list)
    causal_steps: list[str] = Field(default_factory=list)
    assumptions_made: list[str] = Field(default_factory=list)
    confidence: float = 0.0
    gaps_acknowledged: list[str] = Field(default_factory=list)
    heuristics_injected: Optional[list[InjectedHeuristic]] = None
    retrieval_meta: dict = Field(default_factory=dict)
    response_time_ms: int = 0
    degraded: bool = False
    run_count: int = 1


class QuestionSummary(BaseModel):
    id: str
    text: str
    status: str
    is_holdout: bool
    gap_type: Optional[str] = None
    created_at: Optional[str] = None


class ExpertAnswer(BaseModel):
    id: str
    question_id: str
    answer: str
    sources_used: list[str] = Field(default_factory=list)
    gap_type_hint: Optional[str] = None
    causal_chain_note: Optional[str] = None


class LearningEvent(BaseModel):
    id: str
    question_id: str
    gap_type: GapType
    gap_type_overridden: bool = False
    description: str
    missing_evidence: list[str] = Field(default_factory=list)
    correct_causal_link: Optional[str] = None
    classifier_confidence: Optional[float] = None


class Heuristic(BaseModel):
    id: str
    text: str
    retrieval_hint: Optional[RetrievalHint] = None
    gap_type: str
    source_question_id: str
    usage_count: int = 0
    last_used_at: Optional[str] = None
    created_at: Optional[str] = None


# --------------------------------------------------------------------------- #
# Request bodies
# --------------------------------------------------------------------------- #
class IngestRequest(BaseModel):
    text: str = Field(..., max_length=2000)


class InvestigateRequest(BaseModel):
    question_id: str


class ExpertRequest(BaseModel):
    question_id: str
    answer: str = Field(..., max_length=4000)
    sources_used: list[str] = Field(default_factory=list)
    gap_type_hint: Optional[str] = None
    causal_chain_note: Optional[str] = None


class V2Request(BaseModel):
    question_id: str


class ResetRequest(BaseModel):
    confirm: bool = False
