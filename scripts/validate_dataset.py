#!/usr/bin/env python3
"""
Dataset integrity validator (Execution PRD section 8.7).

Runs at seed time and in CI. Uses only the Python standard library so it is fast,
dependency-free, and easy to explain. It proves the synthetic corpus is internally
consistent BEFORE we spend time embedding it or running the pipeline.

It asserts:
  1. Every ground-truth `relevant_sources` document id exists in the corpus.
  2. Every `bridge.value` (a shared date / id / person / reference) appears in >= 2
     source documents -- i.e. the cross-source join the question depends on is real.
  3. Gap-type counts match the spec (section 8.2).
  4. Every question in questions.json has a ground-truth entry, and vice versa.
  5. No PII patterns (emails, phone numbers, SSNs) appear in the synthetic data (NFR-05).

A failure exits non-zero with a precise message so startup / CI can abort (section 15.4).
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# Expected gap-type distribution from Execution PRD section 8.2.
EXPECTED_GAP_COUNTS = {
    "MISSING_CROSS_SOURCE": 3,
    "MISSING_CAUSAL_LINK": 3,
    "MISSING_SOURCE": 3,
    "WRONG_CAUSATION": 2,
    "WRONG_SCOPE": 2,
}

# Patterns that would indicate real / sensitive data slipped in (NFR-05).
# Phone is validated by digit count below (>= 10 digits) so ISO dates like
# "2024-03-14" (8 digits) do not false-positive.
PII_PATTERNS = {
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "phone": re.compile(r"\+?\d[\d\s().-]{8,}\d"),
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
}


def load_json(name: str):
    return json.loads((DATA_DIR / name).read_text())


def build_corpus() -> dict[str, str]:
    """Return {document_id: searchable_text} across all four source types."""
    docs: dict[str, str] = {}

    for ticket in load_json("issue_tracker.json"):
        doc_id = f"issue_tracker/{ticket['id']}"
        docs[doc_id] = " | ".join(str(v) for v in ticket.values())

    for msg in load_json("slack_archive.json"):
        doc_id = f"slack/{msg['id']}"
        docs[doc_id] = " | ".join(str(v) for v in msg.values())

    for commit in load_json("git_log.json"):
        doc_id = f"git_log/{commit['sha']}"
        docs[doc_id] = " | ".join(str(v) for v in commit.values())

    for path in sorted((DATA_DIR / "wiki").glob("*.md")):
        doc_id = f"wiki/{path.stem}"
        docs[doc_id] = path.read_text()

    return docs


def main() -> int:
    errors: list[str] = []
    questions = load_json("questions.json")
    ground_truth = load_json("ground_truth.json")
    corpus = build_corpus()

    # ---- Check 4: questions and ground truth line up ----
    q_ids = {q["id"] for q in questions}
    gt_ids = set(ground_truth)
    for missing in q_ids - gt_ids:
        errors.append(f"[gt] question {missing} has no ground_truth entry")
    for orphan in gt_ids - q_ids:
        errors.append(f"[gt] ground_truth {orphan} has no question")

    # ---- Check 1: relevant_sources exist ----
    for qid, gt in ground_truth.items():
        for src in gt["relevant_sources"]:
            if src not in corpus:
                errors.append(f"[{qid}] relevant_source '{src}' not found in corpus")

    # ---- Check 2: bridge value appears in >= 2 documents ----
    for qid, gt in ground_truth.items():
        bridge = gt.get("bridge") or {}
        value = str(bridge.get("value", "")).strip()
        if not value:
            errors.append(f"[{qid}] missing bridge.value")
            continue
        hits = [doc_id for doc_id, text in corpus.items() if value in text]
        if len(hits) < 2:
            errors.append(
                f"[{qid}] bridge '{value}' appears in {len(hits)} document(s); "
                f"need >= 2 for a real cross-source join (found: {hits})"
            )

    # ---- Check 3: gap-type counts ----
    counts = Counter(gt["gap_type"] for gt in ground_truth.values())
    for gap_type, expected in EXPECTED_GAP_COUNTS.items():
        if counts.get(gap_type, 0) != expected:
            errors.append(
                f"[gap-counts] {gap_type}: expected {expected}, got {counts.get(gap_type, 0)}"
            )

    # ---- Check 5: no PII ----
    for doc_id, text in corpus.items():
        for label, pattern in PII_PATTERNS.items():
            match = pattern.search(text)
            if not match:
                continue
            # A phone number needs >= 10 digits; this filters out dates/IDs.
            if label == "phone" and sum(c.isdigit() for c in match.group()) < 10:
                continue
            errors.append(f"[pii] {doc_id} contains a possible {label}: '{match.group()}'")

    # ---- Report ----
    if errors:
        print("DATASET VALIDATION FAILED:\n")
        for err in errors:
            print(f"  - {err}")
        print(f"\n{len(errors)} problem(s) found.")
        return 1

    print("Dataset validation passed.")
    print(f"  questions:        {len(questions)}")
    print(f"  corpus documents: {len(corpus)}")
    print(f"  gap-type counts:  {dict(counts)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
