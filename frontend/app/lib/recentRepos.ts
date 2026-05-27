export type RecentRepo = {
  source: string;
  repoId: string;
  label: string;
  lastUsed: number;
};

const KEY = "codebase-rag-recent-repos";

export function loadRecentRepos(): RecentRepo[] {
  if (typeof window === "undefined") return [];
  try {
    return JSON.parse(localStorage.getItem(KEY) || "[]") as RecentRepo[];
  } catch {
    return [];
  }
}

export function addRecentRepo(entry: Omit<RecentRepo, "lastUsed">): RecentRepo[] {
  const list = loadRecentRepos().filter((r) => r.repoId !== entry.repoId);
  const next: RecentRepo[] = [{ ...entry, lastUsed: Date.now() }, ...list].slice(0, 8);
  localStorage.setItem(KEY, JSON.stringify(next));
  return next;
}

/** Remove from recent list and clear browser-stored chat for that repo. */
export function removeRecentRepo(repoId: string): RecentRepo[] {
  const next = loadRecentRepos().filter((r) => r.repoId !== repoId);
  localStorage.setItem(KEY, JSON.stringify(next));
  if (typeof window !== "undefined") {
    localStorage.removeItem(`codebase-rag-chat-history:${repoId}`);
    localStorage.removeItem(`codebase-rag-chat-usage:${repoId}`);
  }
  return next;
}
