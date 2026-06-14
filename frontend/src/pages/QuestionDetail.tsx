import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { api } from "../lib/api";
import {
  ConfidenceBadge,
  ErrorBox,
  GapBadge,
  Loading,
  Panel,
  StatusBadge,
} from "../components/ui";
import type { Trace, TraceSummary } from "../lib/types";
import EvidenceGraph from "../components/EvidenceGraph";

const TABS = ["Investigation", "Expert", "Comparison"] as const;

const GAP_DESCRIPTIONS = [
  { type: "MISSING_SOURCE",       desc: "AI never retrieved the authoritative document" },
  { type: "MISSING_CAUSAL_LINK",  desc: "AI had the facts but didn't connect cause to effect" },
  { type: "WRONG_SCOPE",          desc: "AI answered current state instead of why it changed" },
  { type: "WRONG_CAUSATION",      desc: "AI blamed the wrong cause" },
  { type: "MISSING_CROSS_SOURCE", desc: "AI had both sources but never joined them" },
];

function Accordion({
  title,
  children,
  defaultOpen = true,
}: {
  title: string;
  children: React.ReactNode;
  defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="border border-slate-800 rounded-lg">
      <button
        onClick={() => setOpen(!open)}
        className="w-full text-left px-3 py-2 text-xs font-medium text-slate-300 flex justify-between"
      >
        {title}
        <span className="text-slate-600">{open ? "−" : "+"}</span>
      </button>
      {open && <div className="px-3 pb-3">{children}</div>}
    </div>
  );
}

function GapsPill({ gaps }: { gaps: string[] }) {
  const [open, setOpen] = useState(false);
  return (
    <div>
      <button
        onClick={() => setOpen(!open)}
        className="text-xs bg-amber-500/10 text-amber-400 border border-amber-800/50 rounded px-2 py-0.5 flex items-center gap-1.5"
      >
        <span>⚠ {gaps.length} gap{gaps.length > 1 ? "s" : ""}</span>
        <span className="text-amber-700">{open ? "−" : "+"}</span>
      </button>
      {open && (
        <ul className="mt-1.5 text-xs text-amber-300/80 space-y-0.5 pl-1">
          {gaps.map((g, i) => (
            <li key={i}>· {g}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

function SourceRow({
  source,
}: {
  source: { document_id: string; similarity: number; excerpt: string };
}) {
  const [open, setOpen] = useState(false);
  return (
    <div className="text-xs py-1.5 border-b border-slate-800/70 last:border-0">
      <div className="flex items-center justify-between">
        <span className="font-mono text-slate-400">{source.document_id}</span>
        <div className="flex items-center gap-2 shrink-0 ml-2">
          <span className="text-slate-600">{(source.similarity * 100).toFixed(0)}%</span>
          <button
            onClick={() => setOpen(!open)}
            className="text-slate-700 hover:text-slate-500 w-4 text-center"
          >
            {open ? "−" : "+"}
          </button>
        </div>
      </div>
      {open && (
        <div className="mt-1 text-slate-500 leading-relaxed">{source.excerpt.slice(0, 200)}</div>
      )}
    </div>
  );
}

function TraceView({ trace }: { trace: Trace | TraceSummary }) {
  if (trace.degraded) {
    return (
      <div className="rounded-lg border border-amber-800 bg-amber-950/30 text-amber-200 text-sm p-4">
        The system has low confidence and may be missing evidence. Please provide an expert answer
        to help it learn.
      </div>
    );
  }
  return (
    <div className="space-y-3">
      {/* Confidence + response time (response time in tooltip) */}
      <div className="flex items-center gap-2">
        <ConfidenceBadge value={trace.confidence} />
        <span
          className="text-xs text-slate-600 cursor-default"
          title={`${trace.response_time_ms} ms`}
        >
          {(trace.response_time_ms / 1000).toFixed(1)}s
        </span>
      </div>

      {/* Answer — primary content */}
      <p className="text-slate-100 leading-relaxed">{trace.answer}</p>

      {/* Gaps pill — only when gaps exist */}
      {trace.gaps_acknowledged.length > 0 && (
        <GapsPill gaps={trace.gaps_acknowledged} />
      )}

      {/* Reasoning chain — expanded by default (core proof) */}
      {trace.causal_steps.length > 0 && (
        <Accordion title={`Reasoning chain (${trace.causal_steps.length} steps)`} defaultOpen={true}>
          <ol className="list-decimal list-inside text-sm text-slate-300 space-y-1">
            {trace.causal_steps.map((c, i) => (
              <li key={i}>{c}</li>
            ))}
          </ol>
        </Accordion>
      )}

      {/* Sources — collapsed by default (supporting evidence) */}
      <Accordion title={`Sources (${trace.sources_consulted.length})`} defaultOpen={false}>
        {trace.sources_consulted.map((s, i) => (
          <SourceRow key={i} source={s} />
        ))}
      </Accordion>

      {/* Assumptions — collapsed by default */}
      {trace.assumptions_made.length > 0 && (
        <Accordion title="Assumptions" defaultOpen={false}>
          <ul className="list-disc list-inside text-sm text-slate-400">
            {trace.assumptions_made.map((a, i) => (
              <li key={i}>{a}</li>
            ))}
          </ul>
        </Accordion>
      )}
    </div>
  );
}

function V1SummaryCard({ trace }: { trace: Trace | TraceSummary }) {
  const [expanded, setExpanded] = useState(false);
  if (expanded) {
    return (
      <div className="space-y-3">
        <TraceView trace={trace} />
        <button
          onClick={() => setExpanded(false)}
          className="text-xs text-slate-600 hover:text-slate-400"
        >
          − collapse
        </button>
      </div>
    );
  }
  return (
    <div className="space-y-2">
      <ConfidenceBadge value={trace.confidence} />
      <p className="text-slate-300 text-sm leading-relaxed line-clamp-4">{trace.answer}</p>
      {trace.gaps_acknowledged.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {trace.gaps_acknowledged.slice(0, 3).map((g, i) => (
            <span
              key={i}
              className="text-xs bg-amber-500/10 text-amber-400 border border-amber-800/50 rounded px-1.5 py-0.5"
            >
              {g.length > 55 ? g.slice(0, 55) + "…" : g}
            </span>
          ))}
          {trace.gaps_acknowledged.length > 3 && (
            <span className="text-xs text-amber-600">
              +{trace.gaps_acknowledged.length - 3} more
            </span>
          )}
        </div>
      )}
      <button
        onClick={() => setExpanded(true)}
        className="text-xs text-slate-600 hover:text-slate-400"
      >
        + expand full trace
      </button>
    </div>
  );
}

export default function QuestionDetail() {
  const { id = "" } = useParams();
  const qc = useQueryClient();
  const [tab, setTab] = useState<(typeof TABS)[number]>("Investigation");

  const { data, isLoading, error } = useQuery({
    queryKey: ["question", id],
    queryFn: () => api.getQuestion(id),
  });

  const refresh = () => qc.invalidateQueries({ queryKey: ["question", id] });
  const investigate = useMutation({ mutationFn: () => api.investigate(id), onSuccess: refresh });
  const runV2 = useMutation({ mutationFn: () => api.runV2(id), onSuccess: refresh });

  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox message="Could not load this question." />;

  const v1 = data.traces["1"];
  const v2 = data.traces["2"];

  return (
    <div className="space-y-5">
      <div>
        <Link to="/" className="text-xs text-slate-500 hover:text-slate-300">
          ← back to feed
        </Link>
        <div className="flex items-start justify-between mt-1">
          <h1 className="text-xl font-semibold">{data.question.text}</h1>
          <div className="flex flex-col items-end gap-2">
            <StatusBadge status={data.question.status} />
            <GapBadge gap={data.learning_event?.gap_type} />
          </div>
        </div>
      </div>

      <div className="flex gap-1 border-b border-slate-800">
        {TABS.map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-4 py-2 text-sm -mb-px border-b-2 ${
              tab === t
                ? "border-indigo-500 text-indigo-300"
                : "border-transparent text-slate-400"
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      {tab === "Investigation" && (
        <Panel title="V1 — first-attempt reasoning">
          {v1 ? (
            <TraceView trace={v1} />
          ) : (
            <button
              onClick={() => investigate.mutate()}
              disabled={investigate.isPending}
              className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-sm"
            >
              {investigate.isPending ? "Investigating…" : "Run V1 investigation"}
            </button>
          )}
          {investigate.error && <ErrorBox message={(investigate.error as Error).message} />}
        </Panel>
      )}

      {tab === "Expert" && (
        <ExpertTab
          id={id}
          v1={v1}
          onDone={refresh}
          learningEvent={data.learning_event}
          expertAnswer={data.expert_answer}
        />
      )}

      {tab === "Comparison" && (
        <ComparisonTab
          id={id}
          hasV1={!!v1}
          hasV2={!!v2}
          v1={v1}
          v2={v2}
          runV2={() => runV2.mutate()}
          pending={runV2.isPending}
          error={runV2.error as Error | null}
          learningEvent={data.learning_event}
        />
      )}
    </div>
  );
}

function ExpertTab({ id, v1, onDone, learningEvent, expertAnswer }: any) {
  const [answer, setAnswer] = useState("");
  const [sources, setSources] = useState<string[]>([]);
  const [overriding, setOverriding] = useState(false);

  const submit = useMutation({
    mutationFn: () =>
      api.submitExpert({ question_id: id, answer, sources_used: sources, gap_type_hint: null }),
    onSuccess: onDone,
  });

  const override = useMutation({
    mutationFn: (gapType: string) =>
      api.submitExpert({
        question_id: id,
        answer: expertAnswer?.answer ?? answer,
        sources_used: expertAnswer?.sources_used ?? sources,
        gap_type_hint: gapType,
      }),
    onSuccess: () => {
      setOverriding(false);
      onDone();
    },
  });

  if (!v1) return <ErrorBox message="Run a V1 investigation first." />;

  return (
    <div className="grid md:grid-cols-2 gap-4">
      {/* Compact V1 summary — expert glances, doesn't re-read */}
      <Panel title="V1 (summary)">
        <V1SummaryCard trace={v1} />
      </Panel>

      <Panel title="Your expert correction">
        {learningEvent ? (
          <div className="space-y-3">
            <div className="text-xs text-slate-500">Gap identified by classifier</div>
            <div className="flex items-center gap-3 flex-wrap">
              <GapBadge gap={learningEvent.gap_type} />
              {!overriding && (
                <button
                  onClick={() => setOverriding(true)}
                  className="text-xs text-slate-500 hover:text-slate-300 underline"
                >
                  Wrong? Change →
                </button>
              )}
            </div>
            <p className="text-sm text-slate-400 leading-relaxed">{learningEvent.description}</p>
            {overriding && (
              <div className="border border-slate-700 rounded-lg p-3 space-y-1">
                <div className="text-xs text-slate-500 mb-2">Select the correct gap type:</div>
                {GAP_DESCRIPTIONS.map((g) => (
                  <button
                    key={g.type}
                    disabled={override.isPending}
                    onClick={() => override.mutate(g.type)}
                    className="w-full text-left px-3 py-2 rounded-lg hover:bg-slate-800 disabled:opacity-40"
                  >
                    <span className="text-sm text-slate-200 font-medium">{g.type}</span>
                    <span className="text-xs text-slate-500 ml-2">{g.desc}</span>
                  </button>
                ))}
                <button
                  onClick={() => setOverriding(false)}
                  className="text-xs text-slate-600 hover:text-slate-400 pt-1 px-3"
                >
                  Cancel
                </button>
              </div>
            )}
            {override.error && <ErrorBox message={(override.error as Error).message} />}
            <div className="text-xs text-emerald-500">Heuristic extracted. Ready to run V2.</div>
          </div>
        ) : (
          <div className="space-y-3">
            <textarea
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
              rows={5}
              placeholder="The correct answer…"
              className="w-full bg-slate-800 rounded-lg px-3 py-2 text-sm outline-none"
            />
            <div className="flex flex-wrap gap-3 text-xs text-slate-400">
              {["issue_tracker", "slack", "wiki", "git_log"].map((s) => (
                <label key={s} className="flex items-center gap-1">
                  <input
                    type="checkbox"
                    checked={sources.includes(s)}
                    onChange={(e) =>
                      setSources(
                        e.target.checked ? [...sources, s] : sources.filter((x) => x !== s)
                      )
                    }
                  />
                  {s}
                </label>
              ))}
            </div>
            <button
              disabled={!answer.trim() || submit.isPending}
              onClick={() => submit.mutate()}
              className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 text-sm"
            >
              {submit.isPending ? "Analyzing…" : "Submit & learn"}
            </button>
            {submit.error && <ErrorBox message={(submit.error as Error).message} />}
          </div>
        )}
      </Panel>
    </div>
  );
}

function ComparisonAnswerCard({
  title,
  trace,
  newSources = [],
}: {
  title: string;
  trace: any;
  newSources?: string[];
}) {
  const [expanded, setExpanded] = useState(false);
  return (
    <Panel title={title}>
      <div className="space-y-3">
        <div className="flex items-center gap-2">
          <ConfidenceBadge value={trace.confidence} />
          <span
            className="text-xs text-slate-600 cursor-default"
            title={`${trace.response_time_ms} ms`}
          >
            {(trace.response_time_ms / 1000).toFixed(1)}s
          </span>
        </div>

        <p className="text-slate-100 text-sm leading-relaxed">{trace.answer}</p>

        {newSources.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-xs text-slate-500">New:</span>
            {newSources.map((docId: string) => (
              <span
                key={docId}
                className="text-xs bg-emerald-500/15 text-emerald-300 border border-emerald-800 rounded px-1.5 py-0.5 font-mono"
              >
                {docId}
              </span>
            ))}
          </div>
        )}

        {trace.gaps_acknowledged?.length > 0 && (
          <GapsPill gaps={trace.gaps_acknowledged} />
        )}

        <button
          onClick={() => setExpanded(!expanded)}
          className="text-xs text-slate-600 hover:text-slate-400"
        >
          {expanded ? "− hide trace" : "+ show trace"}
        </button>

        {expanded && (
          <div className="border-t border-slate-800 pt-3 space-y-2">
            {trace.causal_steps?.length > 0 && (
              <div>
                <div className="text-xs text-slate-500 mb-1">Reasoning chain</div>
                <ol className="list-decimal list-inside text-xs text-slate-300 space-y-1">
                  {trace.causal_steps.map((c: string, i: number) => (
                    <li key={i}>{c}</li>
                  ))}
                </ol>
              </div>
            )}
            {trace.sources_consulted?.length > 0 && (
              <div>
                <div className="text-xs text-slate-500 mb-1">
                  Sources ({trace.sources_consulted.length})
                </div>
                {trace.sources_consulted.map((s: any, i: number) => (
                  <div key={i} className="flex items-center justify-between text-xs py-0.5">
                    <span className="font-mono text-slate-400">{s.document_id}</span>
                    <span className="text-slate-600">{(s.similarity * 100).toFixed(0)}%</span>
                  </div>
                ))}
              </div>
            )}
            {trace.assumptions_made?.length > 0 && (
              <div>
                <div className="text-xs text-slate-500 mb-1">Assumptions</div>
                <ul className="list-disc list-inside text-xs text-slate-400">
                  {trace.assumptions_made.map((a: string, i: number) => (
                    <li key={i}>{a}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </div>
    </Panel>
  );
}

function ComparisonTab({
  id,
  hasV1,
  hasV2,
  v1,
  v2,
  runV2,
  pending,
  error,
  learningEvent,
}: any) {
  const { data: comp } = useQuery({
    queryKey: ["comparison", id],
    queryFn: () => api.getComparison(id),
    enabled: hasV2,
  });
  const [graphOpen, setGraphOpen] = useState(false);
  const [graphV, setGraphV] = useState<1 | 2>(2);

  if (!hasV1) return <ErrorBox message="Run V1 first." />;
  if (!hasV2)
    return (
      <Panel title="V2 — reasoning with learned heuristics">
        <button
          onClick={runV2}
          disabled={pending}
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-sm"
        >
          {pending ? "Running V2…" : "Run V2 (apply learned heuristics)"}
        </button>
        {error && <ErrorBox message={error.message} />}
      </Panel>
    );

  const v1DocIds = new Set((v1?.sources_consulted ?? []).map((s: any) => s.document_id));
  const newInV2 = (v2?.sources_consulted ?? [])
    .filter((s: any) => !v1DocIds.has(s.document_id))
    .map((s: any) => s.document_id);

  return (
    <div className="space-y-4">
      {comp?.transferred_from && (
        <div className="rounded-lg bg-emerald-500/15 border border-emerald-700 text-emerald-300 text-sm px-4 py-2">
          Transferred learning: a heuristic created from <b>{comp.transferred_from}</b> fired on
          this question — never corrected here.
        </div>
      )}

      {/* Outcome panel first — primary payoff */}
      {comp?.ready && (
        <Panel>
          <div className="flex flex-wrap items-center gap-6">
            <div className="text-3xl font-bold text-emerald-400">
              +{comp.improvement_score} points
            </div>
            <Delta label="Evidence coverage" value={comp.deltas?.evidence_coverage_label} />
            <Delta label="Causal steps" value={`+${comp.deltas?.causal_steps}`} />
            <Delta label="Confidence" value={`+${comp.deltas?.confidence}`} />
            <Delta
              label="Similarity"
              value={
                comp.sim_v1_pct != null && comp.sim_v2_pct != null
                  ? `${comp.sim_v1_pct}% → ${comp.sim_v2_pct}%`
                  : `+${comp.deltas?.similarity}%`
              }
            />
            {comp.root_cause_v2 != null && (
              <Delta
                label="Root cause"
                value={comp.root_cause_v2 ? "✓ identified" : "✗ not identified"}
                color={comp.root_cause_v2 ? "emerald" : "rose"}
              />
            )}
            {newInV2.length > 0 && (
              <div>
                <div className="text-xs text-slate-500 mb-1">New sources in V2</div>
                <div className="flex flex-wrap gap-1.5">
                  {newInV2.map((docId: string) => (
                    <span
                      key={docId}
                      className="text-xs bg-emerald-500/15 text-emerald-300 border border-emerald-800 rounded px-2 py-0.5 font-mono"
                    >
                      {docId}
                    </span>
                  ))}
                </div>
              </div>
            )}
            {v1.gaps_acknowledged?.length > 0 &&
              v2 &&
              v2.gaps_acknowledged?.length < v1.gaps_acknowledged?.length && (
                <div>
                  <div className="text-xs text-slate-500">Gaps resolved</div>
                  <div className="text-emerald-400 text-sm">
                    {v1.gaps_acknowledged.length} → {v2.gaps_acknowledged.length} acknowledged
                  </div>
                </div>
              )}
          </div>
        </Panel>
      )}

      {/* Gap context + heuristic applied — explanation row */}
      {comp?.ready && (learningEvent || (comp.injected_heuristics?.length ?? 0) > 0) && (
        <div className="grid md:grid-cols-2 gap-4">
          {learningEvent && (
            <div className="rounded-lg border border-slate-700 bg-slate-900/50 px-4 py-3 flex items-start gap-3">
              <GapBadge gap={learningEvent.gap_type} />
              <p className="text-sm text-slate-400 leading-relaxed">{learningEvent.description}</p>
            </div>
          )}
          {(comp.injected_heuristics?.length ?? 0) > 0 && (
            <Panel title="Heuristic applied">
              {comp.injected_heuristics?.map((h: any) => (
                <Link
                  key={h.heuristic_id}
                  to="/heuristics"
                  className="block rounded-lg border border-slate-800 p-2 hover:border-slate-600"
                >
                  <div className="text-xs text-indigo-300 mb-1">
                    {h.similarity}% match{h.transferred && " · transferred"}
                  </div>
                  <div className="text-sm text-slate-300">{h.text}</div>
                  <div className="text-xs text-slate-600 mt-1">from {h.source_question_id}</div>
                </Link>
              ))}
            </Panel>
          )}
        </div>
      )}

      {/* V1 vs V2 answer cards — compact, expandable */}
      <div className="grid md:grid-cols-2 gap-4">
        <ComparisonAnswerCard title="V1 — first attempt" trace={v1} />
        <ComparisonAnswerCard
          title="V2 — with learned heuristics"
          trace={v2}
          newSources={newInV2}
        />
      </div>

      {/* Evidence graph — collapsed by default */}
      <div className="border border-slate-800 rounded-xl overflow-hidden">
        <button
          onClick={() => setGraphOpen(!graphOpen)}
          className="w-full flex items-center justify-between px-4 py-3 text-sm text-slate-400 hover:text-slate-300 hover:bg-slate-800/30"
        >
          <span className="font-medium text-slate-300">Evidence graph</span>
          <div className="flex items-center gap-3">
            {graphOpen && (
              <div
                className="flex gap-1 text-xs"
                onClick={(e) => e.stopPropagation()}
              >
                {[1, 2].map((v) => (
                  <button
                    key={v}
                    onClick={() => setGraphV(v as 1 | 2)}
                    className={`px-2 py-1 rounded ${
                      graphV === v ? "bg-indigo-500/30 text-indigo-200" : "text-slate-500"
                    }`}
                  >
                    V{v}
                  </button>
                ))}
              </div>
            )}
            <span className="text-slate-600">{graphOpen ? "−" : "+"}</span>
          </div>
        </button>
        {graphOpen && (
          <div className="px-4 pb-4">
            <EvidenceGraph trace={graphV === 1 ? v1 : v2} animate={graphV === 2} />
          </div>
        )}
      </div>
    </div>
  );
}

function Delta({
  label,
  value,
  color,
}: {
  label: string;
  value?: string;
  color?: "emerald" | "rose";
}) {
  const valueClass =
    color === "emerald"
      ? "text-emerald-400"
      : color === "rose"
      ? "text-rose-400"
      : "text-slate-200";
  return (
    <div>
      <div className="text-xs text-slate-500">{label}</div>
      <div className={`text-lg font-semibold ${valueClass}`}>{value}</div>
    </div>
  );
}
