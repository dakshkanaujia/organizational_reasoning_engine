import { NavLink, Route, Routes } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import Feed from "./pages/Feed";
import QuestionDetail from "./pages/QuestionDetail";
import Dashboard from "./pages/Dashboard";
import HeuristicLibrary from "./pages/HeuristicLibrary";
import Sources from "./pages/Sources";
import { api } from "./lib/api";

const tabs = [
  { to: "/", label: "Question Feed", end: true },
  { to: "/dashboard", label: "Learning Dashboard" },
  { to: "/heuristics", label: "Heuristic Library" },
  { to: "/sources/wiki", label: "Source Browser" },
];

export default function App() {
  const qc = useQueryClient();
  const reset = useMutation({
    mutationFn: api.reset,
    onSuccess: () => qc.invalidateQueries(),
  });

  const handleReset = () => {
    if (!window.confirm("Reset all traces, heuristics, and learning events? Corpus stays. This cannot be undone.")) return;
    reset.mutate();
  };

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-800 bg-slate-900/60 backdrop-blur sticky top-0 z-10">
        <div className="max-w-6xl mx-auto px-6 py-3 flex items-center gap-6">
          <div className="font-semibold tracking-tight">
            <span className="text-indigo-400">ORE</span> · Organizational Reasoning Engine
          </div>
          <nav className="flex gap-1 text-sm">
            {tabs.map((t) => (
              <NavLink
                key={t.to}
                to={t.to}
                end={t.end}
                className={({ isActive }) =>
                  `px-3 py-1.5 rounded-md ${
                    isActive ? "bg-indigo-500/20 text-indigo-300" : "text-slate-400 hover:text-slate-200"
                  }`
                }
              >
                {t.label}
              </NavLink>
            ))}
          </nav>
          <div className="ml-auto">
            <button
              onClick={handleReset}
              disabled={reset.isPending}
              className="px-3 py-1.5 rounded-md text-sm text-slate-500 hover:text-rose-400 hover:bg-rose-500/10 disabled:opacity-40 transition"
            >
              {reset.isPending ? "Resetting…" : "Reset demo"}
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-6 py-6">
        <Routes>
          <Route path="/" element={<Feed />} />
          <Route path="/q/:id" element={<QuestionDetail />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/heuristics" element={<HeuristicLibrary />} />
          <Route path="/heuristics/:id" element={<HeuristicLibrary />} />
          <Route path="/sources/:type" element={<Sources />} />
        </Routes>
      </main>
    </div>
  );
}
