import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { NavLink, useParams } from "react-router-dom";
import { api } from "../lib/api";
import { ErrorBox, Loading, Panel } from "../components/ui";

const TYPES = ["issue_tracker", "slack", "wiki", "git_log"];

export default function Sources() {
  const { type = "wiki" } = useParams();
  const [q, setQ] = useState("");
  const { data, isLoading, error } = useQuery({
    queryKey: ["sources", type, q],
    queryFn: () => api.listSources(type, q || undefined),
  });

  return (
    <div className="space-y-4">
      <div className="flex gap-2 flex-wrap">
        {TYPES.map((t) => (
          <NavLink key={t} to={`/sources/${t}`}
            className={({ isActive }) => `px-3 py-1.5 rounded-md text-sm ${isActive ? "bg-slate-700 text-white" : "text-slate-400 hover:text-slate-200"}`}>
            {t}
          </NavLink>
        ))}
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search this source…"
          className="ml-auto bg-slate-800 rounded-lg px-3 py-1.5 text-sm outline-none" />
      </div>

      <p className="text-xs text-slate-600">Read-only view of the synthetic corpus — verify the cross-source joins are real, not staged.</p>

      {isLoading && <Loading />}
      {error && <ErrorBox message="Could not load source." />}

      <div className="grid gap-3">
        {data?.map((d) => (
          <Panel key={d.document_id}>
            <div className="flex justify-between text-xs text-slate-500 mb-1">
              <span className="text-slate-300">{d.title}</span>
              <span>{d.document_id} · {d.meta}</span>
            </div>
            <pre className="text-sm text-slate-300 whitespace-pre-wrap font-sans">{d.body}</pre>
          </Panel>
        ))}
      </div>
    </div>
  );
}
