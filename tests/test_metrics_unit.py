"""Unit tests for the metric formulas (Execution PRD section 11) -- pure, no model needed."""
from __future__ import annotations

from app.models.schemas import SourceChunk, Trace
from app.services import metrics


def _trace(doc_ids: list[str], causal: int = 1, conf: float = 0.5) -> Trace:
    return Trace(
        id="t", question_id="Q1", version=1, answer="a",
        sources_consulted=[SourceChunk(source_type="x", document_id=d, excerpt="e") for d in doc_ids],
        causal_steps=["s"] * causal, assumptions_made=[], confidence=conf, gaps_acknowledged=[],
        retrieval_meta={}, response_time_ms=100,
    )


def test_improvement_floor_prevents_blowup():
    # V1 ~ 0 should not explode; FLOOR=0.10 caps the denominator (F8).
    assert metrics.improvement_pct(0.0, 0.5) == 500.0  # clamped to +500
    assert metrics.improvement_pct(0.001, 0.05) <= 500.0


def test_improvement_clamped_range():
    assert -100.0 <= metrics.improvement_pct(0.9, 0.1) <= 500.0
    assert abs(metrics.improvement_pct(0.4, 0.5) - 25.0) < 1e-6  # (0.5-0.4)/0.4 * 100


def test_evidence_coverage_set_overlap():
    t = _trace(["a", "b", "c"])
    assert metrics.evidence_coverage(t, ["a", "b"]) == 1.0       # both relevant present
    assert metrics.evidence_coverage(t, ["a", "z"]) == 0.5       # one of two present
    assert metrics.evidence_coverage(t, []) == 0.0               # no reference


def test_improvement_score_composite_is_bounded():
    v1 = _trace(["a"], causal=1, conf=0.3)
    v2 = _trace(["a", "b"], causal=3, conf=0.8)
    score = metrics.improvement_score(v1, v2, cov_v1=0.5, cov_v2=1.0, sim_v1=0.4, sim_v2=0.8)
    assert 0 <= score <= 100


def test_rag_thresholds():
    assert metrics._rag(80, 75) == "green"
    assert metrics._rag(70, 75) == "yellow"   # within 85% of target
    assert metrics._rag(50, 75) == "red"
    assert metrics._rag(9000, 15000, lower_is_better=True) == "green"
