"""
Fixture generator for replay mode (Execution PRD section 14.3).

Runs the scripted demo loop ONCE against the live LLM and records every model response, keyed by
a hash of its prompt. Afterwards, DEMO_MODE=replay serves those responses with zero network --
the basis for a bulletproof live demo and the backup video.

Run once with a live key:  python -m scripts.generate_fixtures
Then demo offline with:      DEMO_MODE=replay uvicorn app.main:app --port 8000

This is intentionally generated AFTER the pipeline exists (it needs the real prompts).
"""
from __future__ import annotations

import asyncio

from app.config import settings
from app.repositories import database
from app.services import gap_classifier, heuristics, llm, metrics, pipeline, seed
from app.repositories import traces_repo, learning_repo


class RecordingProvider(llm.LLMProvider):
    """Wraps the real provider and saves every (prompt -> response) pair as a replay fixture."""

    def __init__(self) -> None:
        self._inner = llm.AnthropicProvider()

    async def complete(self, system: str, user: str, temperature: float = 0.0) -> str:
        response = await self._inner.complete(system, user, temperature)
        llm.save_fixture(system, user, response)
        return response


async def run() -> None:
    if settings.is_replay:
        raise SystemExit("Set DEMO_MODE=live to generate fixtures (replay can't record).")
    llm._provider = RecordingProvider()

    await database.connect()
    await seed.seed_if_needed()

    # Record V1 for all demo questions.
    for qid in ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8"]:
        await pipeline.investigate(qid, version=1)

    # Teach Q1 (expert -> classify -> compile), then V2 on Q1 and the transfer onto Q7.
    expert = await learning_repo.upsert_expert_answer(
        "Q1",
        metrics.ground_truth()["Q1"]["gold_expert_answer"],
        ["git_log", "slack"], "MISSING_CROSS_SOURCE", None,
    )
    v1 = await traces_repo.get("Q1", 1)
    event = await gap_classifier.classify("Why was the auth-service deployment delayed on March 14?", v1, expert)
    await heuristics.compile_and_store("Why was the auth-service deployment delayed on March 14?", event, expert.answer)
    await pipeline.investigate("Q1", version=2)
    await pipeline.investigate("Q7", version=2)

    # Record the root-cause judge calls used by the dashboard.
    await metrics.compute()

    await database.close()
    print("Fixtures written to data/fixtures/. You can now run with DEMO_MODE=replay.")


if __name__ == "__main__":
    asyncio.run(run())
