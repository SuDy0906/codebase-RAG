"use client";

import { useCallback, useEffect, useState } from "react";
import { RecentRepo, loadRecentRepos, removeRecentRepo } from "../lib/recentRepos";

export default function RecentRepos({
  onSelect,
  onRemove,
  currentRepoId,
}: {
  onSelect: (repo: RecentRepo) => void;
  onRemove?: (repoId: string) => void;
  currentRepoId: string | null;
}) {
  const [repos, setRepos] = useState<RecentRepo[]>([]);

  const refresh = useCallback(() => {
    setRepos(loadRecentRepos());
  }, []);

  useEffect(() => {
    refresh();
  }, [currentRepoId, refresh]);

  const handleRemove = (e: React.MouseEvent, repo: RecentRepo) => {
    e.preventDefault();
    e.stopPropagation();
    removeRecentRepo(repo.repoId);
    setRepos(loadRecentRepos());
    onRemove?.(repo.repoId);
  };

  if (repos.length === 0) return null;

  return (
    <div className="flex flex-wrap gap-2 items-center">
      <span className="text-sm text-zinc-500 shrink-0">Recent</span>
      {repos.map((r) => {
        const active = currentRepoId === r.repoId;
        return (
          <span
            key={r.repoId}
            className={`inline-flex items-stretch text-sm font-medium rounded-xl border overflow-hidden transition-colors ${
              active
                ? "border-indigo-500/60 bg-indigo-950/40"
                : "border-zinc-700/80 bg-zinc-900/30"
            }`}
            title={r.source}
          >
            <button
              type="button"
              onClick={() => onSelect(r)}
              className={`px-3 py-1.5 transition-colors ${
                active ? "text-indigo-300" : "text-zinc-400 hover:text-zinc-200"
              }`}
            >
              {r.label}
            </button>
            <button
              type="button"
              onClick={(e) => handleRemove(e, r)}
              className="px-2 py-1.5 border-l border-zinc-700/60 text-zinc-500 hover:text-zinc-100 hover:bg-zinc-800/80 transition-colors"
              aria-label={`Remove ${r.label} from recent`}
              title="Remove from recent"
            >
              ×
            </button>
          </span>
        );
      })}
    </div>
  );
}
