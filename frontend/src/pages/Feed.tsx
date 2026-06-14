import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { ErrorBox, GapBadge, Loading, StatusBadge } from "../components/ui";

const FILTERS = [
  { key: "all", label: "All" },
  { key: "awaiting", label: "Awaiting Expert", status: "V1_READY" },
  { key: "resolved", label: "Resolved", status: "LEARNING_COMPLETE" },
  { key: "holdout", label: "Held-out", holdout: true },
];

export default function Feed() {
  const qc = useQueryClient();
  const [filter, setFilter] = useState("all");
  const [text, setText] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  const f = FILTERS.find((x) => x.key === filter)!;
  const { data, isLoading, error } = useQuery({
    queryKey: ["questions", filter],
    queryFn: () => api.listQuestions({ status: f.status, holdout: f.holdout }),
  });

  const ingest = useMutation({
    mutationFn: () => api.ingest(text),
    onSuccess: () => {
      setText("");
      qc.invalidateQueries({ queryKey: ["questions"] });
      inputRef.current?.focus();
    },
  });

  return (
    <div className="space-y-5">
      <div className="flex gap-2">
        <input
          ref={inputRef}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && text.trim() && !ingest.isPending) ingest.mutate(); }}
          placeholder="Ask a question… press Enter or click Ask"
          className="flex-1 bg-slate-800 rounded-lg px-4 py-2.5 text-sm outline-none focus:ring-1 focus:ring-indigo-500"
        />
        <button
          disabled={!text.trim() || ingest.isPending}
          onClick={() => ingest.mutate()}
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 text-sm font-medium"
        >
          {ingest.isPending ? "…" : "Ask"}
        </button>
      </div>
      {ingest.error && <p className="text-rose-300 text-xs">{(ingest.error as Error).message}</p>}

      <div className="flex gap-1">
        {FILTERS.map((x) => (
          <button
            key={x.key}
            onClick={() => setFilter(x.key)}
            className={`px-3 py-1.5 rounded-md text-sm ${
              filter === x.key ? "bg-slate-700 text-white" : "text-slate-400 hover:text-slate-200"
            }`}
          >
            {x.label}
          </button>
        ))}
      </div>

      {isLoading && <Loading />}
      {error && <ErrorBox message="Could not connect to the reasoning engine on :8000." />}
      {data && data.length === 0 && <p className="text-slate-500 text-sm py-8 text-center">No questions yet.</p>}

      <div className="grid gap-3">
        {data?.map((q) => (
          <Link
            key={q.id}
            to={`/q/${q.id}`}
            className="block rounded-xl border border-slate-800 bg-slate-900/50 p-4 hover:border-slate-600 transition"
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <div className="text-xs text-slate-500 mb-1">
                  {q.id} {q.is_holdout && "· held-out"}
                </div>
                <div className="text-slate-100">{q.text}</div>
              </div>
              <div className="flex flex-col items-end gap-2 shrink-0">
                <StatusBadge status={q.status} />
                <GapBadge gap={q.gap_type} />
              </div>
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
