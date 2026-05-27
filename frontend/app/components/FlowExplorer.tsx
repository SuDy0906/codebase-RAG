"use client";

import { useCallback, useEffect, useState } from "react";
import { analyzeFlows, fetchFlowDetail, fetchFlowEvidence, fetchFlows } from "../lib/api";
import type { Flow, FlowEdge, FlowGap } from "../lib/flows";

type Props = {
  repoId: string | null;
  indexed: boolean;
  activeFlowId: string | null;
  onActiveFlowChange: (flow: Flow | null) => void;
  onStepHover: (filePath: string | null) => void;
};

export default function FlowExplorer({
  repoId,
  indexed,
  activeFlowId,
  onActiveFlowChange,
  onStepHover,
}: Props) {
  const [flows, setFlows] = useState<Flow[]>([]);
  const [analyzed, setAnalyzed] = useState(false);
  const [loading, setLoading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [status, setStatus] = useState("");
  const [open, setOpen] = useState(false);
  const [category, setCategory] = useState("all");
  const [tab, setTab] = useState<"summary" | "evidence" | "mermaid" | "gaps">("summary");
  const [detailsById, setDetailsById] = useState<Record<string, Flow>>({});
  const [evidenceById, setEvidenceById] = useState<Record<string, { edges?: FlowEdge[]; gaps?: FlowGap[] }>>({});
  const [snippetStep, setSnippetStep] = useState<number | null>(null);

  const loadFlows = useCallback(async () => {
    if (!repoId) {
      setFlows([]);
      setAnalyzed(false);
      return;
    }
    setLoading(true);
    try {
      const data = await fetchFlows(repoId);
      setFlows(data.flows || []);
      setAnalyzed(data.analyzed);
      if (data.flows?.length) setOpen(true);
    } finally {
      setLoading(false);
    }
  }, [repoId]);

  useEffect(() => {
    loadFlows();
  }, [loadFlows]);

  const runAnalyze = async () => {
    if (!repoId) return;
    setAnalyzing(true);
    setOpen(true);
    setStatus("Starting…");
    try {
      for await (const ev of analyzeFlows(repoId)) {
        if (ev.phase && ev.phase !== "done" && ev.phase !== "error") {
          setStatus(String(ev.message || ev.phase));
        }
        if (ev.phase === "done" && Array.isArray(ev.flows)) {
          const next = ev.flows as Flow[];
          setFlows(next);
          setDetailsById(Object.fromEntries(next.map((f) => [f.id, f])));
          setAnalyzed(true);
          if (next.length > 0) onActiveFlowChange(next[0]);
          setStatus(`${next.length} flows`);
        }
        if (ev.phase === "error") throw new Error(String(ev.message));
      }
    } catch (e) {
      setStatus(String(e));
    } finally {
      setAnalyzing(false);
    }
  };

  const selectFlow = async (flow: Flow) => {
    if (!repoId) return;
    setSnippetStep(null);
    const existing = detailsById[flow.id];
    if (existing?.steps?.length) {
      onActiveFlowChange(existing);
      return;
    }
    try {
      const data = await fetchFlowDetail(repoId, flow.id);
      const detail = data.flow as Flow;
      setDetailsById((prev) => ({ ...prev, [flow.id]: detail }));
      onActiveFlowChange(detail);
    } catch {
      onActiveFlowChange(flow);
    }
  };

  const loadEvidence = async (flowId: string) => {
    if (!repoId || evidenceById[flowId]) return;
    try {
      const data = await fetchFlowEvidence(repoId, flowId);
      setEvidenceById((prev) => ({ ...prev, [flowId]: data }));
    } catch {
      setEvidenceById((prev) => ({ ...prev, [flowId]: { edges: [], gaps: [] } }));
    }
  };

  const activeSummary = flows.find((f) => f.id === activeFlowId) ?? null;
  const activeFlow = activeFlowId ? detailsById[activeFlowId] ?? activeSummary : null;
  const categories = ["all", ...Array.from(new Set(flows.map((f) => f.category || "unknown"))).sort()];
  const filteredFlows = category === "all" ? flows : flows.filter((f) => (f.category || "unknown") === category);
  const evidence = activeFlowId ? evidenceById[activeFlowId] : null;

  if (!repoId) return null;

  return (
    <details
      className="shrink-0 mb-2 group"
      open={open}
      onToggle={(e) => setOpen((e.target as HTMLDetailsElement).open)}
    >
      <summary className="flex items-center justify-between gap-2 cursor-pointer list-none py-1">
        <span className="text-xs text-zinc-500 group-open:text-zinc-400">
          Flows{flows.length > 0 ? ` (${flows.length})` : ""}
          {activeFlow ? ` · ${activeFlow.name}` : ""}
        </span>
        <button
          type="button"
          disabled={!indexed || analyzing}
          onClick={(e) => {
            e.preventDefault();
            runAnalyze();
          }}
          className="text-[10px] px-2 py-0.5 rounded text-zinc-500 hover:text-zinc-300 disabled:opacity-40"
        >
          {analyzing ? "…" : analyzed ? "Re-run" : "Analyze"}
        </button>
      </summary>

      <div className="pt-2 space-y-2">
        {!indexed && (
          <p className="text-[11px] text-zinc-600">Index first, then analyze flows.</p>
        )}
        {status && analyzing && <p className="text-[11px] text-zinc-500 truncate">{status}</p>}
        {loading && <div className="h-6 bg-zinc-800/30 rounded animate-pulse" />}

        {flows.length > 0 && (
          <div className="flex gap-1 overflow-x-auto pb-1">
            {categories.map((c) => (
              <button
                key={c}
                type="button"
                onClick={() => setCategory(c)}
                className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] ${
                  category === c
                    ? "bg-violet-950/60 text-violet-200"
                    : "bg-zinc-900/50 text-zinc-500 hover:text-zinc-300"
                }`}
              >
                {c}
              </button>
            ))}
          </div>
        )}

        {filteredFlows.length > 0 && (
          <ul className="space-y-0.5 max-h-24 overflow-y-auto">
            {filteredFlows.map((f) => (
              <li key={f.id}>
                <button
                  type="button"
                  onClick={() => selectFlow(f)}
                  className={`w-full text-left px-2 py-1 rounded text-[11px] truncate ${
                    activeFlowId === f.id
                      ? "bg-violet-950/40 text-violet-200"
                      : "text-zinc-500 hover:bg-zinc-800/40"
                  }`}
                >
                  <span className="truncate">{f.name}</span>
                  <span className="float-right ml-2 flex items-center gap-1 text-[10px] text-zinc-600">
                    {(f.gap_count ?? f.gaps?.length ?? 0) > 0 && <span>gaps {f.gap_count ?? f.gaps?.length}</span>}
                    {f.confidence != null && <span>{Math.round(f.confidence * 100)}%</span>}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}

        {activeFlow && activeFlow.steps.length > 0 && (
          <div className="border-t border-zinc-800/40 pt-2 space-y-2">
            <div className="flex items-center gap-2 text-[10px] text-zinc-600">
              <span>{activeFlow.category || "unknown"}</span>
              {activeFlow.confidence != null && (
                <span>{Math.round(activeFlow.confidence * 100)}% confidence</span>
              )}
              {(activeFlow.gaps?.length || 0) > 0 && <span>{activeFlow.gaps?.length} gaps</span>}
            </div>
            <p className="text-[11px] text-zinc-500 line-clamp-2">{activeFlow.summary}</p>
            <div className="flex gap-1">
              {(["summary", "evidence", "mermaid", "gaps"] as const).map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => {
                    setTab(t);
                    if (t === "evidence" && activeFlowId) loadEvidence(activeFlowId);
                  }}
                  className={`rounded px-2 py-0.5 text-[10px] ${
                    tab === t ? "bg-zinc-800 text-zinc-200" : "text-zinc-600 hover:text-zinc-300"
                  }`}
                >
                  {t}
                </button>
              ))}
            </div>

            {tab === "summary" && (
              <ol className="space-y-1 max-h-64 overflow-y-auto">
                {activeFlow.steps.map((step, idx) => (
                  <li key={`${step.file_path}-${step.order}`} className="relative">
                    <button
                      type="button"
                      onMouseEnter={() => onStepHover(step.file_path)}
                      onMouseLeave={() => onStepHover(null)}
                      onClick={() => setSnippetStep(step.order)}
                      className="w-full text-left rounded-lg border border-zinc-800/50 bg-zinc-950/30 p-2 hover:bg-zinc-900/50"
                      title={step.why || step.explanation_detailed || step.explanation}
                    >
                      <div className="flex gap-2 items-start">
                        <span className="shrink-0 w-5 h-5 flex items-center justify-center rounded bg-violet-900/50 text-violet-300 font-mono text-[10px]">
                          {step.order}
                        </span>
                        <span className="min-w-0 flex-1">
                          <span className="font-mono text-[11px] text-zinc-300 truncate block">
                            {step.symbol_name || step.file_path.split("/").pop()}
                          </span>
                          <span className="font-mono text-[10px] text-zinc-600 truncate block">
                            {step.file_path}
                          </span>
                          {(step.explanation_short || step.explanation) && (
                            <span className="text-[10px] text-zinc-500 line-clamp-2 mt-1 block">
                              {step.explanation_short || step.explanation}
                            </span>
                          )}
                          {step.why && (
                            <span className="text-[10px] text-violet-300/70 line-clamp-2 mt-1 block">
                              Why: {step.why}
                            </span>
                          )}
                        </span>
                      </div>
                    </button>
                    {idx < activeFlow.steps.length - 1 && (
                      <div className="ml-4 h-3 border-l border-violet-800/50" />
                    )}
                  </li>
                ))}
              </ol>
            )}

            {tab === "evidence" && (
              <div className="max-h-56 overflow-y-auto space-y-1">
                {(evidence?.edges || activeFlow.edges || []).map((edge, i) => (
                  <div key={`${edge.source_file}-${edge.target_file}-${i}`} className="rounded border border-zinc-800/50 bg-black/20 p-2 text-[10px] text-zinc-500">
                    <div className="text-zinc-300">{edge.edge_type || edge.label || "edge"} · {Math.round((edge.confidence ?? 0) * 100)}%</div>
                    <div className="font-mono truncate">{edge.source_file || edge.source_order} → {edge.target_file || edge.target_order}</div>
                    {edge.evidence && <div>{edge.evidence}</div>}
                    {edge.snippet && <pre className="mt-1 whitespace-pre-wrap text-zinc-600">{edge.snippet}</pre>}
                  </div>
                ))}
              </div>
            )}

            {tab === "mermaid" && (
              <pre className="max-h-56 overflow-auto rounded bg-black/30 p-2 text-[10px] text-zinc-500 whitespace-pre-wrap">
                {activeFlow.mermaid || "No Mermaid chart generated."}
              </pre>
            )}

            {tab === "gaps" && (
              <div className="max-h-56 overflow-y-auto space-y-1 text-[10px] text-zinc-500">
                {(activeFlow.gaps || []).length === 0 && <p>No gaps detected.</p>}
                {(activeFlow.gaps || []).map((gap, i) => (
                  <div key={`${gap.gap_type}-${i}`} className="rounded border border-zinc-800/50 bg-black/20 p-2">
                    <span className="text-zinc-300">{gap.severity || "info"} · {gap.gap_type}</span>
                    <p>{gap.message}</p>
                    {gap.file_path && <p className="font-mono text-zinc-600">{gap.file_path}</p>}
                  </div>
                ))}
              </div>
            )}

            {snippetStep != null && (
              <div className="rounded-lg border border-violet-900/40 bg-black/40 p-2">
                <div className="flex justify-between text-[10px] text-zinc-500">
                  <span>Snippet preview</span>
                  <button type="button" onClick={() => setSnippetStep(null)} className="hover:text-zinc-300">
                    close
                  </button>
                </div>
                {(() => {
                  const step = activeFlow.steps.find((s) => s.order === snippetStep);
                  return step ? (
                    <pre className="mt-2 max-h-48 overflow-auto whitespace-pre-wrap text-[10px] text-zinc-500">
                      {step.code_snippet || "No snippet available."}
                    </pre>
                  ) : null;
                })()}
              </div>
            )}
          </div>
        )}
      </div>
    </details>
  );
}
