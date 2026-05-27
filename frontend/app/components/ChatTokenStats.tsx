"use client";

export type TurnUsage = {
  question_tokens: number;
  context_tokens: number;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  estimated_usd: number;
};

export type SessionUsage = {
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  estimated_usd: number;
  turns: number;
};

const STORAGE_PREFIX = "codebase-rag-chat-usage:";

export function storageKey(repoId: string): string {
  return `${STORAGE_PREFIX}${repoId}`;
}

export function loadSessionUsage(repoId: string): SessionUsage {
  if (typeof window === "undefined") {
    return { prompt_tokens: 0, completion_tokens: 0, total_tokens: 0, estimated_usd: 0, turns: 0 };
  }
  try {
    const raw = localStorage.getItem(storageKey(repoId));
    if (!raw) return { prompt_tokens: 0, completion_tokens: 0, total_tokens: 0, estimated_usd: 0, turns: 0 };
    const data = JSON.parse(raw);
    return data.session ?? { prompt_tokens: 0, completion_tokens: 0, total_tokens: 0, estimated_usd: 0, turns: 0 };
  } catch {
    return { prompt_tokens: 0, completion_tokens: 0, total_tokens: 0, estimated_usd: 0, turns: 0 };
  }
}

export function saveSessionUsage(repoId: string, session: SessionUsage, turn: TurnUsage): void {
  if (typeof window === "undefined") return;
  const turns = JSON.parse(localStorage.getItem(storageKey(repoId)) || "{}").turns ?? [];
  turns.push(turn);
  localStorage.setItem(
    storageKey(repoId),
    JSON.stringify({ session, turns: turns.slice(-50) })
  );
}

export function mergeTurnIntoSession(session: SessionUsage, turn: TurnUsage): SessionUsage {
  return {
    prompt_tokens: session.prompt_tokens + turn.prompt_tokens,
    completion_tokens: session.completion_tokens + turn.completion_tokens,
    total_tokens: session.total_tokens + turn.total_tokens,
    estimated_usd: session.estimated_usd + turn.estimated_usd,
    turns: session.turns + 1,
  };
}

export function formatTokenCount(n: number): string {
  if (n >= 1000) return `${(n / 1000).toFixed(1)}k`;
  return String(n);
}

export function TurnUsageLine({ usage }: { usage: TurnUsage }) {
  return (
    <p className="text-xs text-zinc-500 mt-3 font-mono">
      ↑{formatTokenCount(usage.prompt_tokens)} prompt · ↓{usage.completion_tokens} completion · ~
      ${usage.estimated_usd.toFixed(4)} Groq
    </p>
  );
}

export function SessionUsageBar({ session }: { session: SessionUsage }) {
  if (session.turns === 0) return null;
  return (
    <div className="px-5 py-2 text-[10px] font-mono text-zinc-600 shrink-0">
      Session ({session.turns} turn{session.turns !== 1 ? "s" : ""}): ↑
      {formatTokenCount(session.prompt_tokens)} · ↓{formatTokenCount(session.completion_tokens)} · ~
      ${session.estimated_usd.toFixed(4)} Groq
    </div>
  );
}
