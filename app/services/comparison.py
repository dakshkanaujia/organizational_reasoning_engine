"""
V1 <-> V2 comparison (Execution PRD section 11.5-11.6, 13.4 frontend climax).

Builds the payload the comparison view renders: the two traces, the heuristics V2 injected
(with provenance), the deltas, the composite improvement score, and -- the strongest reviewer
signal -- whether a heuristic was *transferred* from a different question (e.g. Q1 -> Q7).

As a side effect it stamps heuristic_firings.improved, closing the learning loop's measurement
(section 11.5).
"""
from __future__ import annotations

from app.repositories import heuristics_repo, learning_repo, traces_repo
from app.services import metrics


async def build(question_id: str) -> dict:
    traces = await traces_repo.get_for_question(question_id)
    v1, v2 = traces.get(1), traces.get(2)
    gold = metrics.ground_truth().get(question_id, {})

    if not v1 or not v2:
        return {"question_id": question_id, "v1": _summary(v1), "v2": _summary(v2),
                "ready": False}

    expert = await learning_repo.get_expert_answer(question_id)
    gold_answer = expert.answer if expert else gold.get("_seed_answer", "")
    relevant = gold.get("relevant_sources", [])
    sim_v1 = metrics.similarity(v1.answer, gold_answer) if gold_answer else 0.0
    sim_v2 = metrics.similarity(v2.answer, gold_answer) if gold_answer else 0.0
    cov_v1 = metrics.evidence_coverage(v1, relevant)
    cov_v2 = metrics.evidence_coverage(v2, relevant)
    rc_v2 = await metrics.root_cause_identified(question_id, v2, gold["root_cause"]) if gold.get("root_cause") else None

    # Stamp whether this round's firing(s) improved the answer (section 11.5).
    await heuristics_repo.set_firing_improved(question_id, sim_v2 > sim_v1)

    # Injected heuristics + transfer detection.
    injected = v2.heuristics_injected or []
    transferred_from = None
    injected_out = []
    for inj in injected:
        heuristic = await heuristics_repo.get(inj.heuristic_id)
        source_q = heuristic.source_question_id if heuristic else None
        if source_q and source_q != question_id and transferred_from is None:
            transferred_from = source_q
        injected_out.append({
            "heuristic_id": inj.heuristic_id,
            "text": inj.text,
            "similarity": round(inj.similarity * 100, 1),
            "source_question_id": source_q,
            "transferred": source_q is not None and source_q != question_id,
        })

    return {
        "question_id": question_id,
        "ready": True,
        "v1": _summary(v1),
        "v2": _summary(v2),
        "injected_heuristics": injected_out,
        "deltas": {
            "evidence_coverage": round((cov_v2 - cov_v1) * 100, 1),
            "evidence_coverage_label": f"{_frac(cov_v1, relevant)} -> {_frac(cov_v2, relevant)}",
            "causal_steps": len(v2.causal_steps) - len(v1.causal_steps),
            "confidence": round(v2.confidence - v1.confidence, 2),
            "similarity": round((sim_v2 - sim_v1) * 100, 1),
        },
        "improvement_pct": round(metrics.improvement_pct(sim_v1, sim_v2), 1),
        "improvement_score": metrics.improvement_score(v1, v2, cov_v1, cov_v2, sim_v1, sim_v2),
        "sim_v1_pct": round(sim_v1 * 100, 1),
        "sim_v2_pct": round(sim_v2 * 100, 1),
        "root_cause_v2": rc_v2,
        "transferred_from": transferred_from,
    }


def _frac(coverage: float, relevant: list[str]) -> str:
    return f"{round(coverage * len(relevant))}/{len(relevant)}"


def _summary(trace) -> dict | None:
    if not trace:
        return None
    return {
        "id": trace.id,
        "version": trace.version,
        "answer": trace.answer,
        "sources_consulted": [c.model_dump() for c in trace.sources_consulted],
        "causal_steps": trace.causal_steps,
        "assumptions_made": trace.assumptions_made,
        "confidence": trace.confidence,
        "gaps_acknowledged": trace.gaps_acknowledged,
        "response_time_ms": trace.response_time_ms,
        "degraded": trace.degraded,
    }
