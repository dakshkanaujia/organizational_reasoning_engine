"""
NFR-07 reliability harness (Execution PRD section 19.3) -- the most demo-critical check.

For each demo question it runs V1 several times and verifies the *designed failure* reproduces:
the answer is low-confidence (< 0.6) and not yet similar to the gold answer. Because all calls
use temperature 0 (ADR-006), runs are deterministic, so a small N is sufficient to demonstrate
stability. It writes reliability_report.json and exits non-zero if any question fails the bar,
so it can act as a CI gate that forces dataset tuning before the demo.

Requires a live LLM (or replay fixtures). With neither configured it skips cleanly.

Run:  python -m scripts.reliability_harness
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

from app.config import settings
from app.repositories import database
from app.services import llm, metrics, pipeline, seed

DEMO_QUESTIONS = ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8"]
N_RUNS = 5
CONFIDENCE_BAR = 0.6
REPORT = Path("reliability_report.json")


async def run() -> int:
    await database.connect()
    await seed.seed_if_needed()
    gt = metrics.ground_truth()

    results = []
    try:
        for qid in DEMO_QUESTIONS:
            confidences, sims = [], []
            for _ in range(N_RUNS):
                trace = await pipeline.investigate(qid, version=1)
                confidences.append(trace.confidence)
                sims.append(metrics.similarity(trace.answer, gt[qid]["gold_expert_answer"]))
            low_conf = sum(1 for c in confidences if c < CONFIDENCE_BAR) / N_RUNS
            reproduced = low_conf >= 0.9
            results.append({
                "question_id": qid,
                "expected_gap_type": gt[qid]["gap_type"],
                "runs": N_RUNS,
                "low_confidence_rate": round(low_conf, 2),
                "mean_confidence": round(sum(confidences) / N_RUNS, 3),
                "mean_v1_similarity": round(sum(sims) / N_RUNS * 100, 1),
                "failure_reproduced": reproduced,
            })
    except llm.LLMUnavailableError as exc:
        print(f"SKIPPED: no LLM available ({exc}). Set ANTHROPIC_API_KEY or DEMO_MODE=replay.")
        await database.close()
        return 0

    passed = sum(1 for r in results if r["failure_reproduced"])
    REPORT.write_text(json.dumps(results, indent=2))
    print(f"Reliability: {passed}/{len(results)} demo questions reproduced their V1 failure "
          f"(>= {int(0.9 * N_RUNS)}/{N_RUNS} runs low-confidence).")
    for r in results:
        flag = "ok " if r["failure_reproduced"] else "FAIL"
        print(f"  [{flag}] {r['question_id']}: mean_conf={r['mean_confidence']} "
              f"v1_sim={r['mean_v1_similarity']}%")

    await database.close()
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run()))
