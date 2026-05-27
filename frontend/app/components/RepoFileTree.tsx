"use client";

import { useEffect, useMemo, useState } from "react";
import type { FlowStepMeta } from "../lib/flows";
import { folderPathsForFlow, type Flow } from "../lib/flows";
import { TreeNode, buildFileTree, FileStats } from "../lib/fileTree";

type Props = {
  files: string[];
  statsByFile?: Record<string, FileStats>;
  variant?: "compact" | "explorer";
  filter?: string;
  onFilterChange?: (q: string) => void;
  onSelectFile?: (path: string) => void;
  highlightPaths?: Set<string>;
  flowHighlight?: Map<string, FlowStepMeta>;
  activeStepPath?: string | null;
  dimUnhighlighted?: boolean;
  activeFlow?: Flow | null;
  onStepHover?: (path: string | null) => void;
  defaultExpandDepth?: number;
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

function TreeRow({
  node,
  depth,
  variant,
  expanded,
  onToggle,
  onSelectFile,
  highlightPaths,
  flowHighlight,
  activeStepPath,
  dimUnhighlighted,
  onStepHover,
}: {
  node: TreeNode;
  depth: number;
  variant: "compact" | "explorer";
  expanded: Set<string>;
  onToggle: (path: string) => void;
  onSelectFile?: (path: string) => void;
  highlightPaths?: Set<string>;
  flowHighlight?: Map<string, FlowStepMeta>;
  activeStepPath?: string | null;
  dimUnhighlighted?: boolean;
  onStepHover?: (path: string | null) => void;
}) {
  const isFolder = node.type === "folder";
  const isOpen = expanded.has(node.path);
  const pad = depth * (variant === "compact" ? 12 : 14);
  const textSize = variant === "compact" ? "text-xs" : "text-sm";

  if (isFolder) {
    const onPath = flowHighlight && node.children?.some((c) => {
      const check = (n: TreeNode): boolean => {
        if (n.type === "file" && flowHighlight.has(n.path)) return true;
        return (n.children || []).some(check);
      };
      return check(c);
    });
    return (
      <div key={node.path}>
        <button
          type="button"
          onClick={() => onToggle(node.path)}
          className={`w-full flex items-center gap-1.5 py-1.5 pr-2 rounded-lg hover:bg-zinc-800/60 text-left ${textSize} ${
            onPath ? "text-violet-400/90" : "text-zinc-400"
          }`}
          style={{ paddingLeft: `${8 + pad}px` }}
        >
          <span className="w-3 shrink-0 text-zinc-600">{isOpen ? "▼" : "▶"}</span>
          <span>📁</span>
          <span className="truncate font-medium">{node.name}</span>
        </button>
        {isOpen &&
          node.children?.map((child) => (
            <TreeRow
              key={child.path}
              node={child}
              depth={depth + 1}
              variant={variant}
              expanded={expanded}
              onToggle={onToggle}
              onSelectFile={onSelectFile}
              highlightPaths={highlightPaths}
              flowHighlight={flowHighlight}
              activeStepPath={activeStepPath}
              dimUnhighlighted={dimUnhighlighted}
              onStepHover={onStepHover}
            />
          ))}
      </div>
    );
  }

  const flowMeta = flowHighlight?.get(node.path);
  const citationHighlight = !flowMeta && highlightPaths?.has(node.path);
  const isActiveStep = activeStepPath === node.path;
  const dimmed = dimUnhighlighted && flowHighlight?.size && !flowMeta;

  const title = flowMeta
    ? `${flowMeta.order}. ${node.path}${flowMeta.symbol_name ? ` (${flowMeta.symbol_name})` : ""}\n${flowMeta.explanation}`
    : node.path;

  return (
    <button
      key={node.path}
      type="button"
      title={title}
      onClick={() => onSelectFile?.(node.path)}
      onMouseEnter={() => flowMeta && onStepHover?.(node.path)}
      onMouseLeave={() => flowMeta && onStepHover?.(null)}
      className={`w-full flex items-center gap-2 py-1.5 pr-2 rounded-lg text-left ${textSize} font-mono transition-colors ${
        isActiveStep
          ? "bg-violet-600/30 text-violet-100 ring-1 ring-violet-500/50"
          : flowMeta
            ? "bg-violet-950/40 text-violet-200"
            : citationHighlight
              ? "bg-indigo-950/50 text-indigo-300"
              : dimmed
                ? "text-zinc-600 opacity-50"
                : "text-zinc-300 hover:bg-zinc-800/60"
      }`}
      style={{ paddingLeft: `${20 + pad}px` }}
    >
      <span>📄</span>
      <span className="truncate flex-1">{node.name}</span>
      {flowMeta && (
        <span className="shrink-0 w-5 h-5 flex items-center justify-center rounded-full bg-violet-800/80 text-violet-100 text-[10px] font-sans font-medium">
          {flowMeta.order}
        </span>
      )}
      {!flowMeta && node.chunks != null && (
        <span className="shrink-0 text-[10px] text-zinc-500 tabular-nums">{node.chunks}c</span>
      )}
    </button>
  );
}

export default function RepoFileTree({
  files,
  statsByFile,
  variant = "explorer",
  filter,
  onFilterChange,
  onSelectFile,
  highlightPaths,
  flowHighlight,
  activeStepPath,
  dimUnhighlighted = false,
  activeFlow,
  onStepHover,
  defaultExpandDepth = 1,
  emptyMessage = "No indexed files yet.",
}: Props) {
  const tree = useMemo(
    () => buildFileTree(files, statsByFile),
    [files, statsByFile]
  );
  const filtered = useMemo(
    () => (filter ? filterTree(tree, filter) : tree),
    [tree, filter]
  );

  const [expanded, setExpanded] = useState<Set<string>>(() => new Set());

  useEffect(() => {
    const initial = new Set<string>();
    const addDepth = (nodes: TreeNode[], depth: number) => {
      if (depth >= defaultExpandDepth) return;
      for (const n of nodes) {
        if (n.type === "folder") {
          initial.add(n.path);
          if (n.children) addDepth(n.children, depth + 1);
        }
      }
    };
    addDepth(tree, 0);
    if (activeFlow) {
      for (const fp of folderPathsForFlow(activeFlow)) {
        initial.add(fp);
      }
    }
    setExpanded(initial);
  }, [tree, defaultExpandDepth, activeFlow?.id]);

  const toggle = (path: string) => {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(path)) next.delete(path);
      else next.add(path);
      return next;
    });
  };

  if (files.length === 0) {
    return <p className="text-sm text-zinc-600 py-4">{emptyMessage}</p>;
  }

  const maxH = variant === "compact" ? "max-h-48" : "max-h-[min(50vh,24rem)]";

  return (
    <div className="space-y-3 min-h-0 flex flex-col">
      {onFilterChange != null && (
        <input
          type="search"
          value={filter ?? ""}
          onChange={(e) => onFilterChange(e.target.value)}
          placeholder="Filter files…"
          className="input-field text-sm font-mono shrink-0"
        />
      )}
      <div className={`overflow-y-auto rounded-xl border border-zinc-800/80 flex-1 min-h-0 ${maxH}`}>
        {filtered.length === 0 ? (
          <p className="text-sm text-zinc-600 p-4">No files match filter.</p>
        ) : (
          filtered.map((node) => (
            <TreeRow
              key={node.path || node.name}
              node={node}
              depth={0}
              variant={variant}
              expanded={expanded}
              onToggle={toggle}
              onSelectFile={onSelectFile}
              highlightPaths={highlightPaths}
              flowHighlight={flowHighlight}
              activeStepPath={activeStepPath}
              dimUnhighlighted={dimUnhighlighted}
              onStepHover={onStepHover}
            />
          ))
        )}
      </div>
    </div>
  );
}
