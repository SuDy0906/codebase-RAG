"use client";

import { useEffect, useMemo, useRef, useState, type Ref } from "react";
import type { FlowStepMeta } from "../lib/flows";
import type { Flow } from "../lib/flows";
import { flowStepPairs, glowEdgesForFlow, nodesOnFlowPath } from "../lib/flowPathGlow";
import { buildFileTree, FileStats, TreeNode } from "../lib/fileTree";
import {
  bezierPath,
  edgeKey,
  layoutMindMap,
  nodeCenter,
  NODE_H,
  NODE_W,
  type LayoutNode,
} from "../lib/mindMapLayout";

type Props = {
  files: string[];
  statsByFile?: Record<string, FileStats>;
  filter?: string;
  onFilterChange?: (q: string) => void;
  onSelectFile?: (path: string) => void;
  flowHighlight?: Map<string, FlowStepMeta>;
  activeStepPath?: string | null;
  activeFlow?: Flow | null;
  onStepHover?: (path: string | null) => void;
  dimUnhighlighted?: boolean;
  showTreePathGlow?: boolean;
  emptyMessage?: string;
};

function filterTree(nodes: TreeNode[], query: string): TreeNode[] {
  const q = query.trim().toLowerCase();
  if (!q) return nodes;
  const walk = (node: TreeNode): TreeNode | null => {
    if (node.type === "file") {
      return node.path.toLowerCase().includes(q) || node.name.toLowerCase().includes(q)
        ? node
        : null;
    }
    const kids = (node.children || []).map(walk).filter(Boolean) as TreeNode[];
    if (kids.length > 0) return { ...node, children: kids };
    return node.name.toLowerCase().includes(q) ? { ...node, children: kids } : null;
  };
  return nodes.map(walk).filter(Boolean) as TreeNode[];
}

export default function RepoMindMap({
  files,
  statsByFile,
  filter,
  onFilterChange,
  onSelectFile,
  flowHighlight,
  activeStepPath,
  activeFlow,
  onStepHover,
  dimUnhighlighted = false,
  showTreePathGlow = true,
  emptyMessage = "No indexed files yet.",
}: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [hoveredId, setHoveredId] = useState<string | null>(null);

  const tree = useMemo(() => buildFileTree(files, statsByFile), [files, statsByFile]);
  const filtered = useMemo(
    () => (filter ? filterTree(tree, filter) : tree),
    [tree, filter]
  );

  const layout = useMemo(() => layoutMindMap(filtered), [filtered]);
  const nodeById = useMemo(() => {
    const m = new Map<string, LayoutNode>();
    for (const n of layout.nodes) m.set(n.id, n);
    return m;
  }, [layout.nodes]);

  const glowEdges = useMemo(
    () => (showTreePathGlow ? glowEdgesForFlow(activeFlow ?? null) : new Set<string>()),
    [activeFlow, showTreePathGlow]
  );
  const stepPairs = useMemo(() => flowStepPairs(activeFlow ?? null), [activeFlow]);
  const pathNodes = useMemo(
    () => (showTreePathGlow ? nodesOnFlowPath(activeFlow ?? null) : new Set<string>()),
    [activeFlow, showTreePathGlow]
  );
  const hasFlow = showTreePathGlow && glowEdges.size > 0;

  useEffect(() => {
    if (!activeFlow || !containerRef.current) return;
    const first = activeFlow.steps[0]?.file_path;
    if (!first) return;
    const el = containerRef.current.querySelector(`[data-node-id="${CSS.escape(first)}"]`);
    el?.scrollIntoView({ block: "nearest", inline: "nearest", behavior: "smooth" });
  }, [activeFlow?.id]);

  if (files.length === 0) {
    return <p className="text-sm text-zinc-600 py-4">{emptyMessage}</p>;
  }

  return (
    <MindMapView
      filter={filter}
      onFilterChange={onFilterChange}
      containerRef={containerRef}
      layout={layout}
      nodeById={nodeById}
      glowEdges={glowEdges}
      stepPairs={stepPairs}
      hasFlow={hasFlow}
      pathNodes={pathNodes}
      flowHighlight={flowHighlight}
      activeStepPath={activeStepPath}
      dimUnhighlighted={dimUnhighlighted}
      onSelectFile={onSelectFile}
      onStepHover={onStepHover}
      hoveredId={hoveredId}
      setHoveredId={setHoveredId}
    />
  );
}

function MindMapView({
  filter,
  onFilterChange,
  containerRef,
  layout,
  nodeById,
  glowEdges,
  stepPairs,
  hasFlow,
  pathNodes,
  flowHighlight,
  activeStepPath,
  dimUnhighlighted,
  onSelectFile,
  onStepHover,
  hoveredId,
  setHoveredId,
}: {
  filter?: string;
  onFilterChange?: (q: string) => void;
  containerRef: React.RefObject<HTMLDivElement | null>;
  layout: ReturnType<typeof layoutMindMap>;
  nodeById: Map<string, LayoutNode>;
  glowEdges: Set<string>;
  stepPairs: { from: string; to: string; label?: string }[];
  hasFlow: boolean;
  pathNodes: Set<string>;
  flowHighlight?: Map<string, FlowStepMeta>;
  activeStepPath?: string | null;
  dimUnhighlighted?: boolean;
  onSelectFile?: (path: string) => void;
  onStepHover?: (path: string | null) => void;
  hoveredId: string | null;
  setHoveredId: (id: string | null) => void;
}) {
  return (
    <div className="space-y-3 min-h-0 flex flex-col flex-1">
      {onFilterChange != null && (
        <input
          type="search"
          value={filter ?? ""}
          onChange={(e) => onFilterChange(e.target.value)}
          placeholder="Filter files…"
          className="input-field text-sm font-mono shrink-0"
        />
      )}
      <div
        ref={containerRef as Ref<HTMLDivElement>}
        className="overflow-auto rounded-lg flex-1 min-h-0 max-h-none h-full min-h-[16rem] bg-zinc-950/30"
      >
        <svg
          width={layout.width}
          height={layout.height}
          className="block min-w-full"
          aria-label="Repository mind map"
        >
          <defs>
            <filter id="glow-violet" x="-50%" y="-50%" width="200%" height="200%">
              <feGaussianBlur stdDeviation="2.5" result="blur" />
              <feMerge>
                <feMergeNode in="blur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
            <linearGradient id="flow-edge-gradient" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="#a78bfa" stopOpacity="0.3" />
              <stop offset="50%" stopColor="#c4b5fd" stopOpacity="1" />
              <stop offset="100%" stopColor="#a78bfa" stopOpacity="0.3" />
            </linearGradient>
          </defs>

          {/* Tree structure edges */}
          {layout.edges.map((e) => {
            const from = nodeById.get(e.from);
            const to = nodeById.get(e.to);
            if (!from || !to) return null;
            const { cx: x1, cy: y1 } = nodeCenter(from);
            const { cx: x2, cy: y2 } = nodeCenter(to);
            const startX = from.x + NODE_W;
            const startY = y1;
            const endX = to.x;
            const endY = y2;
            const key = edgeKey(e.from, e.to);
            const glowing = glowEdges.has(key);
            const d = bezierPath(startX, startY, endX, endY);
            return (
              <path
                key={key}
                d={d}
                fill="none"
                stroke={glowing ? "url(#flow-edge-gradient)" : "#3f3f46"}
                strokeWidth={glowing ? 2.5 : 1}
                strokeOpacity={glowing ? 1 : 0.55}
                filter={glowing ? "url(#glow-violet)" : undefined}
                className={glowing ? "mindmap-edge-glow" : undefined}
              />
            );
          })}

          {/* Cross-step flow arcs (execution path between files) */}
          {stepPairs.map((pair, i) => {
            const from = nodeById.get(pair.from);
            const to = nodeById.get(pair.to);
            if (!from || !to) return null;
            const { cx: x1, cy: y1 } = nodeCenter(from);
            const { cx: x2, cy: y2 } = nodeCenter(to);
            const midY = (y1 + y2) / 2 - 48 - i * 12;
            const d = `M ${x1 + NODE_W / 2} ${y1} Q ${(x1 + x2) / 2} ${midY}, ${x2 + NODE_W / 2} ${y2}`;
            return (
              <g key={`flow-${pair.from}-${pair.to}`}>
                <path
                  d={d}
                  fill="none"
                  stroke="#c4b5fd"
                  strokeWidth={2}
                  strokeDasharray="6 4"
                  strokeOpacity={0.85}
                  filter="url(#glow-violet)"
                  className="mindmap-flow-arc"
                />
                {pair.label && (
                  <text
                    x={(x1 + x2) / 2}
                    y={midY - 4}
                    textAnchor="middle"
                    className="fill-violet-200 text-[10px]"
                  >
                    {pair.label}
                  </text>
                )}
              </g>
            );
          })}

          {/* Nodes */}
          {layout.nodes.map((ln) => {
            const { tree } = ln;
            const flowMeta = flowHighlight?.get(tree.path);
            const isActive = activeStepPath === tree.path;
            const dimmed = dimUnhighlighted && flowHighlight?.size && !flowMeta;
            const isFolder = tree.type === "folder";
            const onFlowPath = hasFlow && pathNodes.has(ln.id);

            const title = flowMeta
              ? `${flowMeta.order}. ${tree.path}\n${flowMeta.explanation}`
              : tree.path;

            return (
              <g
                key={ln.id}
                data-node-id={ln.id}
                transform={`translate(${ln.x}, ${ln.y})`}
                opacity={dimmed ? 0.35 : 1}
                className="transition-opacity duration-200"
              >
                <foreignObject width={NODE_W} height={NODE_H} style={{ overflow: "visible" }}>
                  <button
                    type="button"
                    title={title}
                    disabled={isFolder}
                    onClick={() => !isFolder && onSelectFile?.(tree.path)}
                    onMouseEnter={() => {
                      setHoveredId(ln.id);
                      if (flowMeta) onStepHover?.(tree.path);
                    }}
                    onMouseLeave={() => {
                      setHoveredId(null);
                      if (flowMeta) onStepHover?.(null);
                    }}
                    className={`w-full h-full flex items-center gap-1.5 px-2 rounded-lg border text-left text-[11px] font-mono truncate transition-all ${
                      isActive
                        ? "bg-violet-600/40 border-violet-400 text-violet-50 shadow-[0_0_12px_rgba(167,139,250,0.5)]"
                        : flowMeta
                          ? "bg-violet-950/60 border-violet-600/60 text-violet-200 shadow-[0_0_8px_rgba(139,92,246,0.35)]"
                          : onFlowPath && isFolder
                            ? "bg-violet-950/20 border-violet-800/40 text-violet-300/90"
                            : isFolder
                              ? "bg-zinc-900/80 border-zinc-700/60 text-zinc-500 cursor-default"
                              : "bg-zinc-900/90 border-zinc-700/80 text-zinc-300 hover:border-zinc-500 hover:bg-zinc-800/90"
                    }`}
                  >
                    <span className="shrink-0">{isFolder ? "📁" : "📄"}</span>
                    <span className="truncate flex-1">{tree.name}</span>
                    {flowMeta && (
                      <span className="shrink-0 w-4 h-4 flex items-center justify-center rounded-full bg-violet-700 text-[9px] text-white">
                        {flowMeta.order}
                      </span>
                    )}
                  </button>
                </foreignObject>
              </g>
            );
          })}
        </svg>

        {hoveredId && (
          <HoverTip
            node={nodeById.get(hoveredId)}
            flowMeta={
              nodeById.get(hoveredId)?.tree.type === "file"
                ? flowHighlight?.get(hoveredId)
                : undefined
            }
          />
        )}
      </div>
    </div>
  );
}

function HoverTip({
  node,
  flowMeta,
}: {
  node?: LayoutNode;
  flowMeta?: FlowStepMeta;
}) {
  if (!node) return null;
  return (
    <div className="sticky bottom-2 left-2 right-2 mx-2 p-2 rounded-lg bg-zinc-900/95 border border-violet-800/50 text-xs text-zinc-400 pointer-events-none z-10">
      <p className="font-mono text-violet-300 truncate">{node.tree.path}</p>
      {flowMeta && <p className="mt-1 text-zinc-500 line-clamp-3">{flowMeta.explanation}</p>}
    </div>
  );
}
