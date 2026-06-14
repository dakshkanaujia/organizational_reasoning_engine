// Thin fetch wrapper around the backend. Every error from the API uses the same envelope
// ({ error: { code, message } }) so we surface error.message uniformly.
import type {
  Comparison,
  Heuristic,
  Metrics,
  QuestionSummary,
  SourceDoc,
  Trace,
} from "./types";

const BASE = "http://localhost:8000";

async function call<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const message = data?.error?.message || `Request failed (${res.status})`;
    throw new Error(message);
  }
  return data as T;
}

export const api = {
  health: () => call<Record<string, unknown>>("/health"),

  listQuestions: (params?: { status?: string; holdout?: boolean }) => {
    const q = new URLSearchParams();
    if (params?.status) q.set("status", params.status);
    if (params?.holdout !== undefined) q.set("holdout", String(params.holdout));
    const qs = q.toString();
    return call<QuestionSummary[]>(`/questions${qs ? `?${qs}` : ""}`);
  },

  ingest: (text: string) =>
    call<QuestionSummary>("/questions", { method: "POST", body: JSON.stringify({ text }) }),

  getQuestion: (id: string) =>
    call<{
      question: QuestionSummary;
      traces: Record<string, Trace>;
      expert_answer: any;
      learning_event: any;
      ground_truth_gap_type: string | null;
    }>(`/questions/${id}`),

  investigate: (question_id: string) =>
    call<{ trace: Trace; degraded: boolean }>("/investigate", {
      method: "POST",
      body: JSON.stringify({ question_id }),
    }),

  submitExpert: (body: {
    question_id: string;
    answer: string;
    sources_used?: string[];
    gap_type_hint?: string | null;
    causal_chain_note?: string | null;
  }) => call<any>("/expert", { method: "POST", body: JSON.stringify(body) }),

  runV2: (question_id: string) =>
    call<{ trace: Trace; comparison: Comparison }>("/v2", {
      method: "POST",
      body: JSON.stringify({ question_id }),
    }),

  getComparison: (id: string) => call<Comparison>(`/questions/${id}/comparison`),

  listHeuristics: (params?: { q?: string; gap_type?: string; sort?: string }) => {
    const q = new URLSearchParams();
    if (params?.q) q.set("q", params.q);
    if (params?.gap_type) q.set("gap_type", params.gap_type);
    if (params?.sort) q.set("sort", params.sort);
    const qs = q.toString();
    return call<Heuristic[]>(`/heuristics${qs ? `?${qs}` : ""}`);
  },

  getHeuristic: (id: string) => call<any>(`/heuristics/${id}`),

  getMetrics: () => call<Metrics>("/metrics"),

  listSources: (type: string, q?: string) =>
    call<SourceDoc[]>(`/sources/${type}${q ? `?q=${encodeURIComponent(q)}` : ""}`),

  reset: () =>
    call<{ dataset_version: string }>("/admin/reset", {
      method: "POST",
      body: JSON.stringify({ confirm: true }),
    }),
};
