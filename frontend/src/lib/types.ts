// Shapes mirror the backend Pydantic models (app/models/schemas.py).

export type GapType =
  | "MISSING_SOURCE"
  | "MISSING_CAUSAL_LINK"
  | "WRONG_SCOPE"
  | "WRONG_CAUSATION"
  | "MISSING_CROSS_SOURCE";

export interface SourceChunk {
  source_type: string;
  document_id: string;
  chunk_index: number;
  excerpt: string;
  similarity: number;
}

export interface InjectedHeuristic {
  heuristic_id: string;
  text: string;
  similarity: number;
}

export interface Trace {
  id: string;
  question_id: string;
  version: number;
  answer: string;
  sources_consulted: SourceChunk[];
  causal_steps: string[];
  assumptions_made: string[];
  confidence: number;
  gaps_acknowledged: string[];
  heuristics_injected?: InjectedHeuristic[] | null;
  retrieval_meta: Record<string, unknown>;
  response_time_ms: number;
  degraded: boolean;
  run_count: number;
}

export interface QuestionSummary {
  id: string;
  text: string;
  status: string;
  is_holdout: boolean;
  gap_type?: string | null;
  created_at?: string;
}

export interface Heuristic {
  id: string;
  text: string;
  retrieval_hint?: {
    boost_sources: string[];
    expand_terms: string[];
    min_per_boosted_source: number;
  } | null;
  gap_type: string;
  source_question_id: string;
  usage_count: number;
  last_used_at?: string | null;
  created_at?: string | null;
}

export interface Comparison {
  question_id: string;
  ready: boolean;
  v1: TraceSummary | null;
  v2: TraceSummary | null;
  injected_heuristics?: {
    heuristic_id: string;
    text: string;
    similarity: number;
    source_question_id: string | null;
    transferred: boolean;
  }[];
  deltas?: {
    evidence_coverage: number;
    evidence_coverage_label: string;
    causal_steps: number;
    confidence: number;
    similarity: number;
  };
  improvement_pct?: number;
  improvement_score?: number;
  sim_v1_pct?: number;
  sim_v2_pct?: number;
  root_cause_v2?: boolean | null;
  transferred_from?: string | null;
}

export interface TraceSummary {
  id: string;
  version: number;
  answer: string;
  sources_consulted: SourceChunk[];
  causal_steps: string[];
  assumptions_made: string[];
  confidence: number;
  gaps_acknowledged: string[];
  response_time_ms: number;
  degraded: boolean;
}

export interface Metrics {
  similarity: number;
  similarity_v1?: number;
  rouge_l?: number;
  rouge_l_v1?: number;
  root_cause: number;
  evidence_coverage: number;
  gap_resolution: number;
  improvement_pct: number;
  avg_response_time_ms: number;
  test_scenario_coverage: number;
  scored_question_count: number;
  question_count: number;
  passing_scenarios: number;
  total_scenarios: number;
  classifier_accuracy: number | null;
  targets: Record<string, number>;
  rag_status: Record<string, "green" | "yellow" | "red">;
  per_question: PerQuestionMetric[];
  snapshots: Record<string, unknown>[];
  heuristics_created: string[];
}

export interface PerQuestionMetric {
  question_id: string;
  is_holdout: boolean;
  gap_type: string;
  sim_v1: number | null;
  sim_v2: number | null;
  coverage_v1: number | null;
  coverage_v2: number | null;
  root_cause_v2: boolean | null;
  improvement_pct: number | null;
  gap_resolved?: boolean | null;
  rouge_l_v1?: number | null;
  rouge_l_v2?: number | null;
}

export interface SourceDoc {
  document_id: string;
  title: string;
  body: string;
  meta: string;
}
