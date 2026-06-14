"""
End-to-end pipeline tests (Execution PRD section 19.2) with real embeddings/ChromaDB and a
stub LLM. Covers the full learning loop, idempotency, the state machine, and the Q1->Q7 transfer.
"""
from __future__ import annotations


def _teach(client, qid: str):
    """Run V1 + expert correction so a heuristic is compiled for this question."""
    assert client.post("/investigate", json={"question_id": qid}).status_code == 200
    r = client.post("/expert", json={
        "question_id": qid,
        "answer": "The deploy was held because a session-lib hotfix merged on March 14.",
        "sources_used": ["git_log", "slack"],
        "gap_type_hint": "MISSING_CROSS_SOURCE",
    })
    assert r.status_code == 200
    return r.json()


def test_full_learning_loop(client):
    # V1
    v1 = client.post("/investigate", json={"question_id": "Q1"}).json()
    assert v1["trace"]["version"] == 1
    assert v1["degraded"] is False
    assert client.get("/questions/Q1").json()["question"]["status"] == "V1_READY"

    # Expert -> classify -> compile
    taught = _teach(client, "Q1")
    assert taught["learning_event"]["gap_type"] == "MISSING_CROSS_SOURCE"
    assert taught["heuristic"]["id"]
    assert client.get("/questions/Q1").json()["question"]["status"] == "EXPERT_ANSWERED"

    # V2 + comparison
    v2 = client.post("/v2", json={"question_id": "Q1"}).json()
    assert v2["trace"]["version"] == 2
    comp = v2["comparison"]
    assert comp["ready"] is True
    assert comp["v2"]["confidence"] > comp["v1"]["confidence"]
    assert "improvement_pct" in comp
    assert client.get("/questions/Q1").json()["question"]["status"] == "LEARNING_COMPLETE"


def test_investigate_is_idempotent(client):
    client.post("/investigate", json={"question_id": "Q2"})
    client.post("/investigate", json={"question_id": "Q2"})  # double-click
    traces = client.get("/questions/Q2").json()["traces"]
    assert set(traces.keys()) == {"1"}            # exactly one V1 trace, not two
    assert traces["1"]["run_count"] == 2          # re-run counted, not duplicated


def test_v2_requires_v1(client):
    r = client.post("/v2", json={"question_id": "Q3"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "INVALID_STATE_TRANSITION"


def test_q1_heuristic_transfers_to_q7(client):
    # Teach on Q1 only; never correct Q7.
    _teach(client, "Q1")
    client.post("/investigate", json={"question_id": "Q7"})
    comp = client.post("/v2", json={"question_id": "Q7"}).json()["comparison"]

    injected = comp.get("injected_heuristics", [])
    assert injected, "a heuristic should fire on Q7"
    assert comp["transferred_from"] == "Q1"
    assert any(h["transferred"] for h in injected)


def test_metrics_endpoint_shape(client):
    _teach(client, "Q1")
    client.post("/v2", json={"question_id": "Q1"})
    m = client.get("/metrics").json()
    for key in ("similarity", "root_cause", "evidence_coverage", "improvement_pct",
                "test_scenario_coverage", "rag_status", "per_question"):
        assert key in m
    assert m["scored_question_count"] >= 1


def test_ingestion_dedupes_seeded_text(client):
    text = "Why was the auth-service deployment delayed on March 14?"
    r = client.post("/questions", json={"text": text})
    assert r.json()["id"] == "Q1"  # returns the existing seeded question, not a duplicate
