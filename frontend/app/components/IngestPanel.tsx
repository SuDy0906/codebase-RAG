"use client";

import { useEffect, useState } from "react";
import { API, streamSSE } from "../lib/api";

type TokenStats = {
  total_tokens: number;
  total_chunks: number;
  embedding_usd?: number;
  estimated_groq_usd?: number;
  estimated_usd?: number;
  estimated_ingest_seconds?: number;
  embedding_note?: string;
  per_file: { file_path: string; chunks: number; tokens: number }[];
};

function StatsSummary({ data }: { data: TokenStats }) {
  const groqUsd = data.estimated_groq_usd ?? data.estimated_usd ?? 0;
  return (
    <p className="text-sm text-zinc-400 leading-relaxed">
      <span className="text-zinc-200 font-medium">{data.total_chunks}</span> chunks ·{" "}
      <span className="text-zinc-200 font-medium">{data.total_tokens.toLocaleString()}</span> tokens
      <br />
      <span className="text-emerald-400/90">$0 embed</span>
      {data.estimated_ingest_seconds != null && <> · ~{data.estimated_ingest_seconds}s ingest</>}
      <span className="text-zinc-600"> · Groq ~${groqUsd.toFixed(4)}/query</span>
    </p>
  );
}

function PerFileTable({ data }: { data: TokenStats }) {
  return (
    <div className="flex flex-col min-h-0 h-full">
      <p className="text-xs font-medium text-zinc-500 mb-2 shrink-0">
        Per-file breakdown ({data.per_file.length} files)
      </p>
      <div className="flex-1 min-h-0 overflow-auto panel-inset rounded-lg">
        <table className="w-full text-xs">
          <thead className="sticky top-0 bg-zinc-950/95 z-10">
            <tr className="text-zinc-500 border-b border-zinc-800/60">
              <th className="text-left p-2 font-medium">File</th>
              <th className="text-right p-2 font-medium w-14">Chunks</th>
              <th className="text-right p-2 font-medium w-16">Tokens</th>
            </tr>
          </thead>
          <tbody>
            {data.per_file.length === 0 ? (
              <tr>
                <td colSpan={3} className="p-4 text-zinc-600 text-center">
                  No files in breakdown
                </td>
              </tr>
            ) : (
              data.per_file.map((f) => (
                <tr key={f.file_path} className="border-t border-zinc-800/40 hover:bg-zinc-900/40">
                  <td className="p-2 font-mono truncate max-w-[12rem]" title={f.file_path}>
                    {f.file_path}
                  </td>
                  <td className="p-2 text-right text-zinc-400 tabular-nums">{f.chunks}</td>
                  <td className="p-2 text-right text-zinc-400 tabular-nums">
                    {f.tokens.toLocaleString()}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default function IngestPanel({
  onIndexed,
  initialSource = "",
}: {
  onIndexed: (repoId: string, source: string) => void;
  initialSource?: string;
}) {
  const [source, setSource] = useState(initialSource);
  const [status, setStatus] = useState("");
  const [progress, setProgress] = useState(0);
  const [stats, setStats] = useState<TokenStats | null>(null);
  const [estimate, setEstimate] = useState<TokenStats | null>(null);
  const [loading, setLoading] = useState(false);

  const tokenData = stats || estimate;

  useEffect(() => {
    if (initialSource) setSource(initialSource);
  }, [initialSource]);

  const runEstimate = async () => {
    setLoading(true);
    setStatus("Estimating...");
    try {
      const res = await fetch(`${API}/ingest/estimate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ source }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Estimate failed");
      setEstimate(data.token_stats);
      setStatus(`Estimate: ${data.chunk_count} chunks — click Index to search`);
    } catch (e) {
      setStatus(String(e));
    } finally {
      setLoading(false);
    }
  };

  const runIngest = async () => {
    if (!source.trim()) return;
    setLoading(true);
    setStatus("Starting ingest...");
    setProgress(0);
    try {
      for await (const ev of streamSSE(`${API}/ingest`, { source })) {
        if (ev.stage) {
          setStatus(String(ev.message || ev.stage));
          setProgress(Number(ev.progress || 0));
        }
        if (ev.token_stats) setStats(ev.token_stats as TokenStats);
        if (ev.stage === "done" && ev.repo_id) {
          onIndexed(String(ev.repo_id), source);
          setStatus("Index ready");
        }
        if (ev.stage === "error") throw new Error(String(ev.message));
      }
    } catch (e) {
      setStatus(String(e));
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="panel panel-body">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 lg:gap-8 items-start">
        {/* Column 1: index controls */}
        <div className="space-y-3 min-w-0">
          <h2 className="text-lg font-semibold">Index</h2>
          <input
            className="input-field"
            placeholder="GitHub URL or local path"
            value={source}
            onChange={(e) => setSource(e.target.value)}
          />
          <div className="flex gap-2">
            <button
              disabled={loading || !source}
              onClick={runEstimate}
              className="btn-secondary flex-1 text-sm py-2"
            >
              Estimate
            </button>
            <button
              disabled={loading || !source}
              onClick={runIngest}
              className="btn-primary flex-1 text-sm py-2"
            >
              Index
            </button>
          </div>
          {stats && (
            <button
              type="button"
              disabled={loading || !source}
              onClick={runIngest}
              className="text-xs text-zinc-500 hover:text-zinc-300"
            >
              Refresh index
            </button>
          )}
          <div className="h-1 bg-zinc-800/60 rounded-full overflow-hidden">
            <div
              className="h-full bg-indigo-500/90 transition-all duration-300"
              style={{ width: `${Math.round(progress * 100)}%` }}
            />
          </div>
          {status && <p className="text-xs text-zinc-500">{status}</p>}
          {tokenData ? (
            <StatsSummary data={tokenData} />
          ) : (
            <p className="text-xs text-zinc-600 leading-relaxed">
              Estimate previews cost; Index builds the searchable copy.
            </p>
          )}
        </div>

        {/* Column 2: per-file table */}
        <div className="min-w-0 min-h-[12rem] lg:min-h-[10rem] max-h-56 lg:max-h-48 flex flex-col">
          {tokenData ? (
            <PerFileTable data={tokenData} />
          ) : (
            <div className="flex-1 flex items-center justify-center panel-inset rounded-lg p-6">
              <p className="text-xs text-zinc-600 text-center">
                Run Estimate or Index to see per-file chunks and tokens.
              </p>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
