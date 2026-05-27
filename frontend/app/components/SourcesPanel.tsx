"use client";

import { Source } from "./CitationChip";

const LOW = 0.3;

export default function SourcesPanel({
  sources,
  open,
  onToggle,
  onOpenSnippet,
  hideLowConfidence,
}: {
  sources: Source[];
  open: boolean;
  onToggle: () => void;
  onOpenSnippet: (s: Source) => void;
  hideLowConfidence: boolean;
}) {
  const visible = hideLowConfidence
    ? sources.filter((s) => s.score === undefined || s.score >= LOW)
    : sources;

  const lowCount = sources.filter((s) => s.score !== undefined && s.score < LOW).length;
  const weakMajority = sources.length > 0 && lowCount > sources.length / 2;

  if (!open) {
    return (
      <div className="px-5 py-2">
        <button
          type="button"
          onClick={onToggle}
          className="text-sm text-zinc-500 hover:text-zinc-300"
        >
          Show sources ({sources.length})
        </button>
      </div>
    );
  }

  return (
    <div className="border-t border-zinc-800/80 flex flex-col max-h-[min(40vh,22rem)]">
      <div className="flex items-center justify-between px-8 py-5 shrink-0">
        <h3 className="text-sm font-medium text-zinc-300">Retrieved sources</h3>
        <button
          type="button"
          onClick={onToggle}
          className="text-sm text-zinc-500 hover:text-zinc-300"
        >
          Hide
        </button>
      </div>
      <div className="flex-1 overflow-y-auto px-8 pb-8 space-y-5">
        {weakMajority && (
          <p className="text-sm text-amber-200/90 bg-amber-950/30 border border-amber-800/30 rounded-xl px-5 py-4 leading-relaxed">
            Retrieval may be weak — try focusing a file or re-indexing.
          </p>
        )}
        {visible.length === 0 && (
          <p className="text-sm text-zinc-500 py-4">No sources yet.</p>
        )}
        <div className="grid gap-5 sm:grid-cols-2">
          {visible.map((s) => (
            <button
              key={s.id}
              type="button"
              onClick={() => onOpenSnippet(s)}
              className="text-left rounded-xl border border-zinc-800/80 bg-zinc-950/40 p-5 hover:bg-zinc-900/60 hover:border-zinc-700 transition-colors"
            >
              <div className="flex justify-between text-xs text-zinc-500 mb-3">
                <span>[{s.id}]</span>
                {s.score !== undefined && (
                  <span className={s.score < LOW ? "text-amber-400" : "text-emerald-400"}>
                    {Math.round(Math.min(100, Math.max(0, s.score * 100)))}% match
                  </span>
                )}
              </div>
              <p className="font-mono text-sm text-indigo-300/90 truncate">{s.file_path}</p>
              <p className="text-xs text-zinc-500 mt-2">
                Lines {s.start_line}–{s.end_line}
                {s.symbol_name ? ` · ${s.symbol_name}` : ""}
              </p>
              {s.preview && (
                <p className="text-xs text-zinc-400 mt-3 line-clamp-2 leading-relaxed">{s.preview}</p>
              )}
              <div className="h-1.5 mt-4 rounded-full bg-zinc-800 overflow-hidden">
                <div
                  className="h-full bg-indigo-500/80 rounded-full"
                  style={{ width: `${Math.min(100, (s.score ?? 0.5) * 100)}%` }}
                />
              </div>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
