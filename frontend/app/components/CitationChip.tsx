"use client";

import { useCallback, useRef, useState } from "react";
import { fetchSnippet } from "../lib/api";

export type Source = {
  id: number;
  file_path: string;
  start_line: number;
  end_line: number;
  symbol_name?: string;
  preview?: string;
  score?: number;
  retrieval_rank?: number;
};

export default function CitationChip({
  source,
  onClick,
  repoId,
  lowScoreThreshold = 0.3,
}: {
  source: Source;
  onClick: () => void;
  repoId?: string;
  lowScoreThreshold?: number;
}) {
  const [preview, setPreview] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const lowConfidence = source.score !== undefined && source.score < lowScoreThreshold;

  const loadPreview = useCallback(() => {
    if (!repoId || preview) return;
    timer.current = setTimeout(async () => {
      try {
        const text = await fetchSnippet(repoId, source.file_path, source.start_line, source.end_line);
        setPreview(text.slice(0, 400));
      } catch {
        setPreview("(preview unavailable)");
      }
    }, 300);
  }, [repoId, preview, source]);

  const clearPreview = () => {
    if (timer.current) clearTimeout(timer.current);
    setPreview(null);
  };

  return (
    <span className="relative inline-block">
      <button
        onClick={onClick}
        onMouseEnter={loadPreview}
        onMouseLeave={clearPreview}
        title={source.score !== undefined ? `relevance ${source.score}` : undefined}
        className={`inline-flex items-center rounded-full border px-3 py-1 text-xs font-mono hover:bg-zinc-700 transition-colors ${
          lowConfidence
            ? "bg-zinc-900 border-amber-700/60 text-amber-200/90"
            : "bg-zinc-800 border-zinc-600 text-indigo-300"
        }`}
      >
        [{source.id}] {source.file_path}:{source.start_line}-{source.end_line}
      </button>
      {preview && (
        <div className="absolute z-40 bottom-full left-0 mb-1 w-72 max-h-32 overflow-auto rounded-lg border border-zinc-600 bg-zinc-900 p-2 text-[10px] font-mono text-zinc-300 shadow-xl">
          <pre className="whitespace-pre-wrap">{preview}</pre>
        </div>
      )}
    </span>
  );
}
