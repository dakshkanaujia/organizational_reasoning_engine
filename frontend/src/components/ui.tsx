// Small presentational building blocks shared across screens.
import { ReactNode } from "react";

const GAP_COLORS: Record<string, string> = {
  MISSING_SOURCE: "bg-amber-500/20 text-amber-300",
  MISSING_CAUSAL_LINK: "bg-sky-500/20 text-sky-300",
  WRONG_SCOPE: "bg-fuchsia-500/20 text-fuchsia-300",
  WRONG_CAUSATION: "bg-rose-500/20 text-rose-300",
  MISSING_CROSS_SOURCE: "bg-emerald-500/20 text-emerald-300",
};

const STATUS_COLORS: Record<string, string> = {
  INGESTED: "bg-slate-600/40 text-slate-300",
  V1_READY: "bg-blue-500/20 text-blue-300",
  AWAITING_EXPERT: "bg-amber-500/20 text-amber-300",
  EXPERT_ANSWERED: "bg-violet-500/20 text-violet-300",
  LEARNING_COMPLETE: "bg-emerald-500/20 text-emerald-300",
};

export function Badge({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <span className={`inline-block text-xs px-2 py-0.5 rounded-full font-medium ${className}`}>
      {children}
    </span>
  );
}

export function GapBadge({ gap }: { gap?: string | null }) {
  if (!gap) return null;
  return <Badge className={GAP_COLORS[gap] || "bg-slate-600/40"}>{gap.replace(/_/g, " ")}</Badge>;
}

export function StatusBadge({ status }: { status: string }) {
  return <Badge className={STATUS_COLORS[status] || "bg-slate-600/40"}>{status.replace(/_/g, " ")}</Badge>;
}

export function ConfidenceBadge({ value }: { value: number }) {
  const pct = Math.round(value * 100);
  const color = value < 0.4 ? "bg-rose-500/20 text-rose-300" : value < 0.7 ? "bg-amber-500/20 text-amber-300" : "bg-emerald-500/20 text-emerald-300";
  return <Badge className={color}>confidence {pct}%</Badge>;
}

export function Panel({ title, children, right }: { title?: string; children: ReactNode; right?: ReactNode }) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4">
      {(title || right) && (
        <div className="flex items-center justify-between mb-3">
          {title && <h3 className="text-sm font-semibold text-slate-300">{title}</h3>}
          {right}
        </div>
      )}
      {children}
    </div>
  );
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return <div className="text-slate-400 text-sm py-8 text-center animate-pulse">{label}</div>;
}

export function ErrorBox({ message }: { message: string }) {
  return (
    <div className="rounded-lg border border-rose-800 bg-rose-950/40 text-rose-200 text-sm p-4">
      {message}
    </div>
  );
}

export function rag(color?: string) {
  return color === "green"
    ? "text-emerald-400 border-emerald-700"
    : color === "yellow"
    ? "text-amber-400 border-amber-700"
    : "text-rose-400 border-rose-700";
}
