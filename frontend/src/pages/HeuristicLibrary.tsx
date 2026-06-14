import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { api } from "../lib/api";
import { ErrorBox, GapBadge, Loading, Panel } from "../components/ui";

const GAPS = ["", "MISSING_SOURCE", "MISSING_CAUSAL_LINK", "WRONG_SCOPE", "WRONG_CAUSATION", "MISSING_CROSS_SOURCE"];

export default function HeuristicLibrary() {
  const { id } = useParams();
  if (id) return <HeuristicDetail id={id} />;
  return <HeuristicList />;
}

function HeuristicList() {
  const [q, setQ] = useState("");
  const [gap, setGap] = useState("");
  const [sort, setSort] = useState("recent");
  const { data, isLoading, error } = useQuery({
    queryKey: ["heuristics", q, gap, sort],
    queryFn: () => api.listHeuristics({ q, gap_type: gap || undefined, sort }),
  });

  return (
    <div className="space-y-4">
      <div className="flex gap-2">
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search heuristics…"
          className="flex-1 bg-slate-800 rounded-lg px-3 py-2 text-sm outline-none" />
        <select value={gap} onChange={(e) => setGap(e.target.value)} className="bg-slate-800 rounded-lg px-2 text-sm">
          {GAPS.map((g) => <option key={g} value={g}>{g || "All gaps"}</option>)}
        </select>
        <select value={sort} onChange={(e) => setSort(e.target.value)} className="bg-slate-800 rounded-lg px-2 text-sm">
          <option value="recent">Recent</option>
          <option value="usage">Most used</option>
          <option value="last_used">Last used</option>
        </select>
      </div>

      {isLoading && <Loading />}
      {error && <ErrorBox message="Could not load heuristics." />}
      {data && data.length === 0 && <p className="text-slate-500 text-sm py-8 text-center">No heuristics learned yet. Complete a learning loop to grow the library.</p>}

      <div className="grid gap-3">
        {data?.map((h) => (
          <Link key={h.id} to={`/heuristics/${h.id}`} className="block rounded-xl border border-slate-800 bg-slate-900/50 p-4 hover:border-slate-600">
            <div className="flex justify-between items-start gap-3">
              <p className="text-slate-100 text-sm">{h.text}</p>
              <GapBadge gap={h.gap_type} />
            </div>
            <div className="text-xs text-slate-600 mt-2 flex gap-4">
              <span>from {h.source_question_id}</span>
              <span>used {h.usage_count}×</span>
              {h.retrieval_hint && <span className="text-amber-400/70">+ retrieval hint</span>}
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}

function HeuristicDetail({ id }: { id: string }) {
  const { data, isLoading, error } = useQuery({ queryKey: ["heuristic", id], queryFn: () => api.getHeuristic(id) });
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox message="Could not load heuristic." />;

  const h = data.heuristic;
  return (
    <div className="space-y-4">
      <Link to="/heuristics" className="text-xs text-slate-500 hover:text-slate-300">← all heuristics</Link>
      <Panel title="Heuristic" right={<GapBadge gap={h.gap_type} />}>
        <p className="text-slate-100">{h.text}</p>
        {h.retrieval_hint && (
          <div className="mt-3 text-xs text-slate-400 bg-slate-950 rounded-lg p-3">
            <div className="text-amber-400/80 mb-1">Retrieval hint (changes what V2 fetches):</div>
            <div>boost: {h.retrieval_hint.boost_sources.join(", ") || "—"}</div>
            <div>expand terms: {h.retrieval_hint.expand_terms.join(", ") || "—"}</div>
          </div>
        )}
      </Panel>

      <Panel title="Provenance">
        <p className="text-sm text-slate-400">Created from question <b className="text-slate-200">{data.provenance.source_question_id}</b></p>
        {data.provenance.learning_event && (
          <p className="text-sm text-slate-500 mt-1">{data.provenance.learning_event.description}</p>
        )}
        {data.provenance.expert_answer && (
          <p className="text-sm text-slate-400 mt-2 border-l-2 border-slate-700 pl-2">“{data.provenance.expert_answer.answer}”</p>
        )}
      </Panel>

      <Panel title={`Firing history (${data.firings.length})`}>
        {data.firings.length === 0 ? <p className="text-slate-500 text-sm">Not fired yet.</p> : (
          <table className="w-full text-sm">
            <thead><tr className="text-slate-500 text-xs text-left"><th>Question</th><th>Similarity</th><th>Improved?</th></tr></thead>
            <tbody>
              {data.firings.map((f: any) => (
                <tr key={f.id} className="border-t border-slate-800">
                  <td className="py-1"><Link to={`/q/${f.question_id}`} className="text-indigo-300">{f.question_id}</Link></td>
                  <td>{(f.similarity * 100).toFixed(0)}%</td>
                  <td>{f.improved === null ? "—" : f.improved ? "✅" : "❌"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Panel>
    </div>
  );
}
