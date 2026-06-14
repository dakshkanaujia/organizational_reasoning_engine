# ORE — Architecture One-Pager

## The idea
An organization's knowledge isn't just documents — it's the **inference rules** experts apply to
those documents. ORE learns those rules. It answers a question (V1), an expert corrects it, ORE
classifies the *kind* of reasoning gap, compiles a reusable **heuristic**, and uses it to do
better next time (V2) — even on questions it was never corrected on.

## Data flow
1. **Ingest** a question (simulated Slack feed).
2. **Retrieve** — embed the question (MiniLM, local), cosine top-k from each of 4 source
   collections in ChromaDB (issue tracker, Slack, wiki, git log); V1 uses a lean top-2 so gaps are
   visible, V2 uses top-3 (and up to 5 on heuristic-boosted sources), cap 12 chunks, token-budget it.
3. **Reason (V1)** — Claude returns a structured `ReasoningTrace` (answer, sources, causal steps,
   assumptions, confidence, gaps). Parsed → Pydantic-validated → retry once → degraded fallback.
4. **Correct** — an expert submits the right answer (+ optional gap-type hint).
5. **Classify** — an LLM classifies the gap into one of 5 types; an expert hint overrides it.
6. **Compile** — an LLM turns the correction into a heuristic: a rule, a *trigger pattern*
   (indexed for matching), and an optional `retrieval_hint`.
7. **Reason (V2)** — the question retrieves gated heuristics; their hints expand the query /
   boost sources; their text is injected into the prompt; ORE re-answers.
8. **Measure** — metrics scored against a ground-truth oracle (similarity, root cause, evidence
   coverage, gap-resolution rate, response time); comparison view shows the delta and, for
   transferred heuristics, a "learned from Qx" tag.

## Why the pieces are what they are
| Piece | Choice | Why |
|-------|--------|-----|
| Embeddings | local MiniLM (384-d, cosine) | no embedding-API dependency → reproducible offline demo |
| Vector store | ChromaDB embedded | zero infra, persists to disk |
| LLM | Claude (Haiku-class), temp 0 | fast (<15s), deterministic, swappable behind one `LLMProvider` seam |
| State | SQLite, upsert-based | single-user; UNIQUE(question_id, version) prevents duplicate traces with no locks |
| Structured output | prompt-asked JSON + Pydantic + retry | "ask for JSON, parse, check shape, retry once" — nothing exotic to defend |
| Heuristic match | trigger-pattern embedding, gate 0.30 | calibrated so transfer fires under MiniLM (see README) |

## The closed loop in code
`app/services/pipeline.py` is the whole investigation (V1 and V2 in one function).
`app/services/heuristics.py` compiles + selects heuristics (and explains the trigger-pattern fix).
`app/services/metrics.py` is the measurement framework. `app/services/comparison.py` builds the
V1↔V2 climax payload and detects transfer.

## Future roadmap (deliberately not built)
Managed vector store + Postgres at scale; heuristic conflict detection / peer review / expiry;
a calibrated (hosted) embedding model so the 0.70-style gate becomes meaningful; multi-tenant.
