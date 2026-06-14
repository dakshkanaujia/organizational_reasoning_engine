"""
Test fixtures.

We point the app at a throwaway SQLite file + Chroma dir, and swap the LLM for a deterministic
stub (so tests need no API key and no network for the model). Embeddings + ChromaDB are REAL --
they're local and deterministic, so the retrieval and transfer behaviour is genuinely exercised.

The heuristic similarity gate is lowered in tests so the Q1->Q7 transfer fires deterministically
regardless of exact MiniLM scores; the 0.70 production gate is validated separately.
"""
from __future__ import annotations

import json
import os
import tempfile

# Must set env BEFORE importing app.config (settings is read at import time).
_tmp = tempfile.mkdtemp(prefix="ore-test-")
os.environ["SQLITE_PATH"] = os.path.join(_tmp, "test.db")
os.environ["CHROMA_PATH"] = os.path.join(_tmp, "chroma")
os.environ["DEMO_MODE"] = "replay"  # avoid requiring an API key anywhere
os.environ["HEURISTIC_SIM_THRESHOLD"] = "0.30"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.services import llm, prompts  # noqa: E402


class StubProvider(llm.LLMProvider):
    """Returns deterministic, shape-correct JSON depending on which prompt it sees."""

    async def complete(self, system: str, user: str, temperature: float = 0.0) -> str:
        if system == prompts.INVESTIGATION_SYSTEM:
            has_heuristics = "(none)" not in user
            answer = (
                "V2: cross-referencing the dated git commit with the Slack thread, the root cause is clear."
                if has_heuristics
                else "V1: the deployment was delayed; I could not fully connect the evidence."
            )
            return json.dumps({
                "answer": answer,
                "sources_consulted": ["git_log/a91f", "slack/SLK-117"],
                "causal_steps": ["Found the ticket", "Found the commit", "Joined them by date"]
                if has_heuristics else ["Found the ticket"],
                "assumptions_made": [],
                "confidence": 0.82 if has_heuristics else 0.35,
                "gaps_acknowledged": [] if has_heuristics else ["Could not join sources"],
            })
        if system == prompts.GAP_CLASSIFIER_SYSTEM:
            return json.dumps({
                "gap_type": "MISSING_CROSS_SOURCE",
                "description": "Did not join the ticket and the commit by their shared date.",
                "missing_evidence": ["git_log/a91f"],
                "correct_causal_link": "session-lib hotfix on March 14 forced the hold",
                "classifier_confidence": 0.7,
            })
        if system == prompts.HEURISTIC_COMPILER_SYSTEM:
            return json.dumps({
                "heuristic_text": "When a question is about a deployment delay or a blocked release, "
                                  "always align git commit dates with Slack threads on the same date "
                                  "before concluding the root cause.",
                "trigger_pattern": "Questions about why a deployment or release was delayed, blocked, or held",
                "retrieval_hint": {"boost_sources": ["git_log", "slack"],
                                   "expand_terms": ["hotfix", "hold", "blocked"],
                                   "min_per_boosted_source": 5},
            })
        if system == prompts.ROOT_CAUSE_JUDGE_SYSTEM:
            return "YES"
        return "{}"


@pytest.fixture()
def client():
    llm._provider = StubProvider()  # install the stub globally
    from app.main import app

    with TestClient(app) as c:
        yield c
    llm._provider = None
