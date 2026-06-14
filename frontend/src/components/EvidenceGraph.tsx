// A frontend-only projection of a trace (Execution PRD section 13.4 / ADR-008).
// Sources -> causal steps -> answer. No backend graph; we lay it out from the trace payload.
// In V2 the edges are animated to dramatise the reasoning the engine now performs.
import ReactFlow, { Background, Edge, Node } from "reactflow";
import "reactflow/dist/style.css";
import type { TraceSummary } from "../lib/types";

const SOURCE_COLOR: Record<string, string> = {
  issue_tracker: "#f59e0b",
  slack: "#38bdf8",
  wiki: "#a78bfa",
  git_log: "#34d399",
};

export default function EvidenceGraph({ trace, animate }: { trace: TraceSummary; animate: boolean }) {
  const nodes: Node[] = [];
  const edges: Edge[] = [];

  const sources = trace.sources_consulted.slice(0, 6);
  sources.forEach((s, i) => {
    nodes.push({
      id: `src-${i}`,
      position: { x: 0, y: i * 70 },
      data: { label: `${s.source_type}\n${s.document_id.split("/").pop()}` },
      style: {
        background: "#0f172a",
        border: `1px solid ${SOURCE_COLOR[s.source_type] || "#64748b"}`,
        color: "#e2e8f0",
        fontSize: 10,
        width: 150,
        whiteSpace: "pre-line",
      },
      sourcePosition: "right" as any,
      targetPosition: "left" as any,
    });
  });

  const steps = trace.causal_steps.slice(0, 5);
  steps.forEach((step, i) => {
    nodes.push({
      id: `step-${i}`,
      position: { x: 240, y: i * 90 },
      data: { label: step.length > 90 ? step.slice(0, 90) + "…" : step },
      style: {
        background: "#1e293b",
        border: "1px solid #475569",
        color: "#e2e8f0",
        fontSize: 10,
        width: 200,
      },
      sourcePosition: "right" as any,
      targetPosition: "left" as any,
    });
    // Connect each source to the first step (evidence feeding the inference).
    if (i === 0) {
      sources.forEach((_, si) =>
        edges.push({ id: `e-src${si}-step0`, source: `src-${si}`, target: "step-0", animated: animate })
      );
    } else {
      edges.push({ id: `e-step${i - 1}-${i}`, source: `step-${i - 1}`, target: `step-${i}`, animated: animate });
    }
  });

  nodes.push({
    id: "answer",
    position: { x: 500, y: Math.max(0, (steps.length - 1) * 45) },
    data: { label: "Answer" },
    style: { background: "#4338ca", border: "1px solid #6366f1", color: "white", fontSize: 11, width: 120 },
    targetPosition: "left" as any,
  });
  if (steps.length) {
    edges.push({ id: "e-last-answer", source: `step-${steps.length - 1}`, target: "answer", animated: animate });
  }

  return (
    <div style={{ height: 320 }} className="rounded-lg border border-slate-800 bg-slate-950">
      <ReactFlow nodes={nodes} edges={edges} fitView nodesDraggable={false} nodesConnectable={false} elementsSelectable={false} proOptions={{ hideAttribution: true }}>
        <Background color="#1e293b" gap={20} />
      </ReactFlow>
    </div>
  );
}
