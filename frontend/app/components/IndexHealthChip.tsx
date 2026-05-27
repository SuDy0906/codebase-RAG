"use client";

import { useEffect, useState } from "react";
import { fetchIndexStatus } from "../lib/api";

export default function IndexHealthChip({ repoId }: { repoId: string | null }) {
  const [meta, setMeta] = useState<{
    chunk_count?: number;
    embedding_model?: string;
    last_ingest?: string;
    indexed?: boolean;
  } | null>(null);

  useEffect(() => {
    if (!repoId) {
      setMeta(null);
      return;
    }
    fetchIndexStatus(repoId).then(setMeta);
  }, [repoId]);

  if (!repoId || !meta?.indexed) return null;

  const when = meta.last_ingest
    ? new Date(meta.last_ingest).toLocaleString(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      })
    : "—";

  return (
    <div className="inline-flex flex-wrap items-center gap-2 text-xs text-zinc-500">
      <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 shrink-0" title="Indexed" />
      <span>
        <span className="text-zinc-200">{meta.chunk_count ?? "?"}</span> chunks
      </span>
      <span className="text-zinc-600 hidden sm:inline">·</span>
      <span className="truncate max-w-[14rem]">{meta.embedding_model ?? "?"}</span>
      <span className="text-zinc-600 hidden sm:inline">·</span>
      <span className="text-zinc-500">{when}</span>
    </div>
  );
}
