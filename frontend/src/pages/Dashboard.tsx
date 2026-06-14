import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../lib/api";
import { ErrorBox, Loading, Panel, rag } from "../components/ui";
import type { Metrics } from "../lib/types";

const CARDS: { key: keyof Metrics["rag_status"]; label: string; fmt: (m: Metrics) => string; target: string }[] = [
  { key: "similarity", label: "AI→Expert similarity", fmt: (m) => `${m.similarity}%`, target: "≥75%" },
  { key: "root_cause", label: "Root-cause identification", fmt: (m) => `${m.root_cause}%`, target: "≥70%" },
  { key: "evidence_coverage", label: "Evidence coverage", fmt: (m) => `${m.evidence_coverage}%`, target: "≥80%" },
  { key: "gap_resolution", label: "V1→V2 gap resolution", fmt: (m) => `${m.gap_resolution}%`, target: "≥60%" },
  { key: "response_time_ms", label: "Avg response time", fmt: (m) => `${(m.avg_response_time_ms / 1000).toFixed(1)}s`, target: "<15s" },
];

export default function Dashboard() {
  const { data: m, isLoading, error } = useQuery({ queryKey: ["metrics"], queryFn: api.getMetrics });

  if (isLoading) return <Loading label="Computing metrics…" />;
  if (error || !m) return <ErrorBox message="Could not load metrics." />;

  const scored = m.per_question.filter((p) => p.sim_v2 !== null);
  const trend = scored.map((p) => ({ q: p.question_id, V1: p.sim_v1, V2: p.sim_v2 }));
  const rougeTrend = scored.map((p) => ({ q: p.question_id, V1: p.rouge_l_v1 ?? null, V2: p.rouge_l_v2 ?? null }));
  const gapDist = Object.entries(
    m.per_question.reduce<Record<string, number>>((acc, p) => {
      acc[p.gap_type] = (acc[p.gap_type] || 0) + 1;
      return acc;
    }, {})
  ).map(([gap, count]) => ({ gap: gap.replace("MISSING_", "M_").replace(/_/g, " "), count }));

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
        {CARDS.map((c) => (
          <div key={c.key} className={`rounded-xl border bg-slate-900/50 p-4 ${rag(m.rag_status[c.key])}`}>
            <div className="text-xs text-slate-400">{c.label}</div>
            <div className="text-2xl font-bold mt-1">{c.fmt(m)}</div>
            <div className="text-xs text-slate-600 mt-1">target {c.target}</div>
          </div>
        ))}
      </div>

      {m.scored_question_count === 0 && (
        <Panel><p className="text-slate-500 text-sm">No questions have completed the V1→V2 loop yet. Run the loop on a question to populate the scoreboard.</p></Panel>
      )}

      <div className="grid md:grid-cols-2 gap-4">
        <Panel title="Similarity to expert: V1 vs V2 (by question)">
          <ResponsiveContainer width="100%" height={240}>
            <LineChart data={trend}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="q" stroke="#64748b" fontSize={11} />
              <YAxis stroke="#64748b" fontSize={11} domain={[0, 100]} />
              <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid #334155" }} />
              <Legend />
              <Line type="monotone" dataKey="V1" stroke="#f43f5e" strokeWidth={2} />
              <Line type="monotone" dataKey="V2" stroke="#34d399" strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </Panel>

        <Panel title={`ROUGE-L similarity: V1 vs V2 ${m.rouge_l_v1 != null ? `(avg ${m.rouge_l_v1}% → ${m.rouge_l}%)` : ""}`}>
          <ResponsiveContainer width="100%" height={240}>
            <LineChart data={rougeTrend}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="q" stroke="#64748b" fontSize={11} />
              <YAxis stroke="#64748b" fontSize={11} domain={[0, 100]} />
              <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid #334155" }} />
              <Legend />
              <Line type="monotone" dataKey="V1" stroke="#f43f5e" strokeWidth={2} dot={false} />
              <Line type="monotone" dataKey="V2" stroke="#34d399" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </Panel>

        <Panel title="Gap-type distribution">
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={gapDist}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="gap" stroke="#64748b" fontSize={10} />
              <YAxis stroke="#64748b" fontSize={11} allowDecimals={false} />
              <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid #334155" }} />
              <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                {gapDist.map((_, i) => <Cell key={i} fill="#818cf8" />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </Panel>
      </div>

      <Panel title="Diagnostics">
        <div className="flex gap-6 text-sm">
          <div><span className="text-slate-500">Classifier accuracy: </span>{m.classifier_accuracy ?? "—"}%</div>
          <div><span className="text-slate-500">Heuristics created: </span>{m.heuristics_created.length}</div>
          <div><span className="text-slate-500">Scored questions: </span>{m.scored_question_count}/{m.question_count}</div>
        </div>
        <p className="text-xs text-slate-600 mt-2">
          Classifier accuracy is a diagnostic only (never gates pass/fail); the expert can override the classifier.
        </p>
      </Panel>
    </div>
  );
}
