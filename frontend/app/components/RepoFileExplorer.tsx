"use client";

import { useEffect, useMemo, useState } from "react";
import { fetchIndexFileIndex, fetchIndexStatus } from "../lib/api";
import { flowHighlightMap, type Flow } from "../lib/flows";
import type { FileStats } from "../lib/fileTree";
import FlowExplorer from "./FlowExplorer";
import RepoFileTree from "./RepoFileTree";
import RepoMindMap from "./RepoMindMap";

type Props = {
  repoId: string | null;
  indexRefreshKey?: number;
  focusFile: string;
  onSelectFile: (path: string) => void;
  highlightPaths?: Set<string>;
  activeFlow: Flow | null;
  onActiveFlowChange: (flow: Flow | null) => void;
  activeStepPath: string | null;
  onActiveStepPathChange: (path: string | null) => void;
  collapsed?: boolean;
  onCollapsedChange?: (collapsed: boolean) => void;
  layout?: "sidebar" | "mobile" | "grid";
  showTreePathGlow?: boolean;
  showFlowExplorer?: boolean;
  allowTreeView?: boolean;
  title?: string;
};

export default function RepoFileExplorer({
  repoId,
  indexRefreshKey = 0,
  focusFile,
  onSelectFile,
  highlightPaths,
  activeFlow,
  onActiveFlowChange,
  activeStepPath,
  onActiveStepPathChange,
  collapsed: collapsedProp,
  onCollapsedChange,
  layout = "sidebar",
  showTreePathGlow = true,
  showFlowExplorer = true,
  allowTreeView = true,
  title,
}: Props) {
  const [internalCollapsed, setInternalCollapsed] = useState(false);
  const collapsed = collapsedProp ?? internalCollapsed;
  const setCollapsed = onCollapsedChange ?? setInternalCollapsed;

  const [files, setFiles] = useState<string[]>([]);
  const [statsByFile, setStatsByFile] = useState<Record<string, FileStats>>({});
  const [filter, setFilter] = useState("");
  const [loading, setLoading] = useState(false);
  const [indexed, setIndexed] = useState(false);
  const [filesError, setFilesError] = useState<string | null>(null);
  const [viewMode, setViewMode] = useState<"tree" | "map">("map");

  useEffect(() => {
    if (!repoId) {
      setFiles([]);
      setStatsByFile({});
      setIndexed(false);
      setFilesError(null);
      return;
    }
    setLoading(true);
    Promise.all([fetchIndexFileIndex(repoId), fetchIndexStatus(repoId)])
      .then(([fileIndex, status]) => {
        setFiles(fileIndex.files);
        setStatsByFile(fileIndex.statsByFile);
        setIndexed(!!status.indexed);
        setFilesError(fileIndex.ok ? null : fileIndex.error ?? null);
      })
      .finally(() => setLoading(false));
  }, [repoId, indexRefreshKey]);

  const flowHighlight = useMemo(() => flowHighlightMap(activeFlow), [activeFlow]);

  const emptyMessage = !indexed
    ? "Index a repository to browse files."
    : filesError
      ? `${filesError}${repoId ? ` (id: ${repoId.slice(0, 8)}…)` : ""}`
      : "No indexed files yet.";

  const isMobile = layout === "mobile";
  const isGrid = layout === "grid";
  const visibility = isMobile || isGrid ? "flex" : "hidden lg:flex";

  if (!repoId) {
    return (
      <aside
        className={`${visibility} ${
          isGrid ? "w-full h-full" : isMobile ? "w-full" : "w-72 xl:w-80"
        } shrink-0 items-center justify-center panel border-dashed p-6`}
      >
        <p className="text-sm text-zinc-600 text-center">Index a repository to browse the mind map.</p>
      </aside>
    );
  }

  if (!isMobile && !isGrid && collapsed) {
    return (
      <aside className="hidden lg:flex w-10 shrink-0 flex-col items-center border-r border-zinc-800/80 py-4">
        <button
          type="button"
          onClick={() => setCollapsed(false)}
          className="text-xs text-zinc-500 hover:text-zinc-300 [writing-mode:vertical-rl] rotate-180"
          title="Show files"
        >
          Files ▶
        </button>
      </aside>
    );
  }

  return (
    <aside
      className={`${visibility} flex flex-col panel overflow-hidden h-full ${
        isGrid ? "w-full min-h-[28rem]" : isMobile ? "w-full max-h-[85vh]" : viewMode === "map" ? "w-72 xl:w-80" : "w-64"
      } ${!isMobile && !isGrid ? "max-h-[min(44rem,75vh)]" : ""}`}
    >
      <div className="flex items-center justify-between px-4 py-3 border-b border-zinc-800/50 shrink-0">
        <h3 className="text-sm font-medium text-zinc-300">{title ?? (isGrid ? "Mind map" : "Files")}</h3>
        <div className="flex items-center gap-1">
          {allowTreeView ? (
          <div className="flex rounded-lg border border-zinc-700/80 p-0.5 text-[10px]">
            <button
              type="button"
              onClick={() => setViewMode("map")}
              className={`px-2 py-1 rounded-md transition-colors ${
                viewMode === "map" ? "bg-violet-900/50 text-violet-200" : "text-zinc-500 hover:text-zinc-300"
              }`}
              title="Mind map with glowing flow paths"
            >
              Map
            </button>
            <button
              type="button"
              onClick={() => setViewMode("tree")}
              className={`px-2 py-1 rounded-md transition-colors ${
                viewMode === "tree" ? "bg-zinc-700/80 text-zinc-200" : "text-zinc-500 hover:text-zinc-300"
              }`}
            >
              Tree
            </button>
          </div>
          ) : (
            <div className="flex items-center gap-1 text-[10px]">
              <button
                type="button"
                onClick={() => setViewMode("map")}
                className="rounded-lg border border-violet-800/60 bg-violet-950/40 px-2 py-1 text-violet-200"
              >
                Map
              </button>
              <button
                type="button"
                onClick={() => onActiveStepPathChange(null)}
                className="rounded-lg border border-zinc-800 bg-zinc-950 px-2 py-1 text-zinc-500 hover:text-zinc-300"
                title="Keep animated flow lines, clear selected node focus"
              >
                Animated flows
              </button>
              <button
                type="button"
                onClick={() => setFilter("")}
                className="rounded-lg border border-zinc-800 bg-zinc-950 px-2 py-1 text-zinc-500 hover:text-zinc-300"
              >
                Clear filter
              </button>
            </div>
          )}
          {!isMobile && !isGrid && (
            <button
              type="button"
              onClick={() => setCollapsed(true)}
              className="text-xs text-zinc-500 hover:text-zinc-300 ml-1"
            >
              Hide
            </button>
          )}
        </div>
      </div>
      <div className="flex-1 overflow-hidden px-3 pb-3 min-h-0 flex flex-col">
        {showFlowExplorer && (
          <FlowExplorer
            repoId={repoId}
            indexed={indexed}
            activeFlowId={activeFlow?.id ?? null}
            onActiveFlowChange={onActiveFlowChange}
            onStepHover={onActiveStepPathChange}
          />
        )}
        {loading ? (
          <div className="space-y-2 animate-pulse flex-1">
            {[1, 2, 3, 4, 5].map((i) => (
              <div key={i} className="h-6 bg-zinc-800/50 rounded" />
            ))}
          </div>
        ) : viewMode === "map" ? (
          <RepoMindMap
            files={files}
            statsByFile={statsByFile}
            filter={filter}
            onFilterChange={setFilter}
            onSelectFile={onSelectFile}
            flowHighlight={flowHighlight}
            activeStepPath={activeStepPath}
            dimUnhighlighted={!!activeFlow}
            showTreePathGlow={showTreePathGlow}
            activeFlow={activeFlow}
            onStepHover={onActiveStepPathChange}
            emptyMessage={emptyMessage}
          />
        ) : (
          <RepoFileTree
            files={files}
            statsByFile={statsByFile}
            variant="explorer"
            filter={filter}
            onFilterChange={setFilter}
            onSelectFile={onSelectFile}
            highlightPaths={highlightPaths}
            flowHighlight={flowHighlight}
            activeStepPath={activeStepPath}
            dimUnhighlighted={!!activeFlow}
            activeFlow={activeFlow}
            onStepHover={onActiveStepPathChange}
            emptyMessage={emptyMessage}
            defaultExpandDepth={1}
          />
        )}
      </div>
    </aside>
  );
}
