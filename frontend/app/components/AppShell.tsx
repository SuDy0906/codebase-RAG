"use client";

import { useCallback, useEffect, useState } from "react";
import { fetchIndexStatus } from "../lib/api";
import type { Flow } from "../lib/flows";
import { addRecentRepo, RecentRepo } from "../lib/recentRepos";
import ChatPanel from "./ChatPanel";
import IndexHealthChip from "./IndexHealthChip";
import IngestPanel from "./IngestPanel";
import RecentRepos from "./RecentRepos";
import RepoFileExplorer from "./RepoFileExplorer";
import FlowExplorer from "./FlowExplorer";
import ThemeToggle from "./ThemeToggle";

export default function AppShell() {
  const [repoId, setRepoId] = useState<string | null>(null);
  const [lastSource, setLastSource] = useState("");
  const [focusFile, setFocusFile] = useState("");
  const [highlightPaths, setHighlightPaths] = useState<Set<string>>(new Set());
  const [activeFlow, setActiveFlow] = useState<Flow | null>(null);
  const [activeStepPath, setActiveStepPath] = useState<string | null>(null);
  const [indexRefreshKey, setIndexRefreshKey] = useState(0);
  const [flowModalOpen, setFlowModalOpen] = useState(false);

  const onIndexed = useCallback((id: string, source: string) => {
    setRepoId(id);
    setLastSource(source);
    setActiveFlow(null);
    setActiveStepPath(null);
    setIndexRefreshKey((k) => k + 1);
    const label = source.split(/[/\\]/).pop() || id.slice(0, 8);
    addRecentRepo({ repoId: id, source, label });
  }, []);

  const onSelectRecent = (r: RecentRepo) => {
    setRepoId(r.repoId);
    setLastSource(r.source);
  };

  const onRemoveRecent = (removedId: string) => {
    if (repoId === removedId) {
      setRepoId(null);
      setLastSource("");
      setFocusFile("");
      setActiveFlow(null);
      setActiveStepPath(null);
    }
  };

  const explorerProps = {
    repoId,
    indexRefreshKey,
    focusFile,
    onSelectFile: setFocusFile,
    highlightPaths,
    activeFlow,
    onActiveFlowChange: setActiveFlow,
    activeStepPath,
    onActiveStepPathChange: setActiveStepPath,
  };

  return (
    <main className="max-w-[88rem] mx-auto px-5 sm:px-8 lg:px-10 py-8 lg:py-10">
      <header className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
        <div className="space-y-3 min-w-0">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-zinc-50">
              Codebase RAG Assistant
            </h1>
            <p className="text-zinc-500 text-sm mt-1">
              Index a repo, then explore the map and chat with citations.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <IndexHealthChip repoId={repoId} />
            <RecentRepos
              onSelect={onSelectRecent}
              onRemove={onRemoveRecent}
              currentRepoId={repoId}
            />
          </div>
        </div>
        <ThemeToggle />
      </header>

      <div className="flex flex-col gap-6">
        <IngestPanel
          onIndexed={(id, source) => onIndexed(id, source)}
          initialSource={lastSource}
        />

        <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_16rem] gap-6 items-stretch min-h-[min(42rem,72vh)]">
          <div className="min-w-0 min-h-[28rem] h-full">
            <ChatPanel
              repoId={repoId}
              focusFile={focusFile}
              onFocusFileChange={setFocusFile}
              onHighlightPathsChange={setHighlightPaths}
            />
          </div>
          <FlowTabsPanel
            repoId={repoId}
            activeFlow={activeFlow}
            activeFlowId={activeFlow?.id ?? null}
            onActiveFlowChange={setActiveFlow}
            onStepHover={setActiveStepPath}
            onOpen={() => setFlowModalOpen(true)}
          />
        </div>

        {flowModalOpen && (
          <FlowMapModal
            onClose={() => setFlowModalOpen(false)}
            explorerProps={explorerProps}
          />
        )}
      </div>
    </main>
  );
}

function FlowTabsPanel({
  repoId,
  activeFlow,
  activeFlowId,
  onActiveFlowChange,
  onStepHover,
  onOpen,
}: {
  repoId: string | null;
  activeFlow: Flow | null;
  activeFlowId: string | null;
  onActiveFlowChange: (flow: Flow | null) => void;
  onStepHover: (path: string | null) => void;
  onOpen: () => void;
}) {
  const [tab, setTab] = useState<"flows" | "mindMap">("flows");
  const [indexed, setIndexed] = useState(false);

  useEffect(() => {
    if (!repoId) {
      setIndexed(false);
      return;
    }
    let cancelled = false;
    fetchIndexStatus(repoId)
      .then((status) => {
        if (!cancelled) setIndexed(!!status.indexed);
      })
      .catch(() => {
        if (!cancelled) setIndexed(false);
      });
    return () => {
      cancelled = true;
    };
  }, [repoId]);

  return (
    <aside className="panel p-4 flex flex-col gap-3 min-h-[16rem] lg:min-h-full overflow-hidden">
      <div>
        <p className="text-xs uppercase tracking-[0.2em] text-zinc-600">Explore</p>
        <h2 className="text-sm font-medium text-zinc-200 mt-1">Flows & mind map</h2>
      </div>

      <div className="grid grid-cols-2 rounded-xl border border-zinc-800/80 bg-zinc-950/40 p-1 text-xs">
        <button
          type="button"
          onClick={() => setTab("flows")}
          className={`rounded-lg px-2 py-1.5 ${
            tab === "flows" ? "bg-violet-950/70 text-violet-100" : "text-zinc-500 hover:text-zinc-300"
          }`}
        >
          Flows
        </button>
        <button
          type="button"
          onClick={() => setTab("mindMap")}
          className={`rounded-lg px-2 py-1.5 ${
            tab === "mindMap" ? "bg-violet-950/70 text-violet-100" : "text-zinc-500 hover:text-zinc-300"
          }`}
        >
          Mind map
        </button>
      </div>

      {tab === "flows" ? (
        <div className="min-h-0 flex-1 overflow-y-auto pr-1">
          <FlowExplorer
            repoId={repoId}
            indexed={indexed}
            activeFlowId={activeFlowId}
            onActiveFlowChange={onActiveFlowChange}
            onStepHover={onStepHover}
          />
        </div>
      ) : (
        <div className="flex flex-col gap-3">
          <p className="text-xs text-zinc-500">
            Opens an opaque modal with only the mind map. The selected flow is drawn with animated lines.
          </p>
          <button
            type="button"
            disabled={!repoId}
            onClick={onOpen}
            className="rounded-xl border border-violet-700/60 bg-violet-950/30 px-3 py-2 text-sm text-violet-100 hover:bg-violet-900/40 disabled:opacity-40 disabled:hover:bg-violet-950/30"
          >
            Open mind map modal
          </button>

          {activeFlow ? (
            <div className="rounded-lg border border-zinc-800/70 bg-zinc-950/40 p-3">
              <p className="text-[10px] text-zinc-600">Animated flow</p>
              <p className="text-xs text-zinc-300 line-clamp-2 mt-1">{activeFlow.name}</p>
              <div className="mt-2 flex flex-wrap gap-1 text-[10px] text-zinc-500">
                <span className="rounded bg-zinc-900 px-1.5 py-0.5">{activeFlow.category || "flow"}</span>
                {activeFlow.confidence != null && (
                  <span className="rounded bg-zinc-900 px-1.5 py-0.5">
                    {Math.round(activeFlow.confidence * 100)}%
                  </span>
                )}
              </div>
            </div>
          ) : (
            <p className="text-xs text-zinc-600">
              Select a flow from the Flows tab before opening the map for animated paths.
            </p>
          )}
          <div className="grid grid-cols-2 gap-2 text-[10px] text-zinc-500">
            <span className="rounded-lg border border-zinc-800 bg-zinc-950/50 px-2 py-1">Animated lines</span>
            <span className="rounded-lg border border-zinc-800 bg-zinc-950/50 px-2 py-1">File hover cards</span>
            <span className="rounded-lg border border-zinc-800 bg-zinc-950/50 px-2 py-1">Filter map</span>
            <span className="rounded-lg border border-zinc-800 bg-zinc-950/50 px-2 py-1">Code nodes</span>
          </div>
        </div>
      )}
    </aside>
  );
}

function FlowMapModal({
  onClose,
  explorerProps,
}: {
  onClose: () => void;
  explorerProps: React.ComponentProps<typeof RepoFileExplorer>;
}) {
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-zinc-950 p-4">
      <div className="w-full max-w-7xl h-[88vh] overflow-hidden flex flex-col rounded-xl border border-zinc-800 bg-zinc-950 shadow-2xl">
        <div className="flex items-center justify-between border-b border-zinc-800/70 px-5 py-4 shrink-0">
          <div>
            <h2 className="text-lg font-semibold text-zinc-100">Mind map</h2>
            <p className="text-xs text-zinc-500 mt-1">
              Animated lines show the selected flow. Use map controls for filter, node focus, and flow-path display.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-zinc-700/80 px-3 py-1.5 text-sm text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800/70"
          >
            Close
          </button>
        </div>
        <div className="min-h-0 flex-1 p-4">
          <RepoFileExplorer
            {...explorerProps}
            layout="grid"
            showTreePathGlow={false}
            showFlowExplorer={false}
            allowTreeView={false}
            title="Mind map"
          />
        </div>
      </div>
    </div>
  );
}
