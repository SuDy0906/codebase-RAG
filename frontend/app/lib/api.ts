"use client";

import type { FlowIndexResponse } from "./flows";
import type { FileStats } from "./fileTree";

export const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export type IndexFileIndexResult = IndexFileIndex & {
  ok: boolean;
  error?: string;
};

export type IndexFileIndex = {
  files: string[];
  statsByFile: Record<string, FileStats>;
};

export type ChatRequestBody = {
  repo_id: string;
  question: string;
  mode?: "rag" | "agentic";
  focus_files?: string[];
  expand_context?: boolean;
  history?: { role: string; content: string }[];
  max_steps?: number;
  tool_debug?: boolean;
  flow_id?: string;
};

export async function* streamSSE(
  url: string,
  body?: unknown,
  signal?: AbortSignal
): AsyncGenerator<Record<string, unknown>> {
  const res = await fetch(url, {
    method: body ? "POST" : "GET",
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
    signal,
  });
  if (!res.ok) {
    let detail = `Request failed: ${res.status}`;
    try {
      const errBody = await res.json();
      if (errBody.detail) {
        detail = typeof errBody.detail === "string" ? errBody.detail : JSON.stringify(errBody.detail);
      }
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  if (!res.body) throw new Error("Empty response body");
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split("\n\n");
    buffer = parts.pop() || "";
    for (const part of parts) {
      const line = part.trim();
      if (line.startsWith("data: ")) {
        yield JSON.parse(line.slice(6));
      }
    }
  }
}

export async function fetchSnippet(
  repoId: string,
  filePath: string,
  startLine: number,
  endLine: number
): Promise<string> {
  const params = new URLSearchParams({
    repo_id: repoId,
    file_path: filePath,
    start_line: String(startLine),
    end_line: String(endLine),
  });
  const res = await fetch(`${API}/snippet?${params}`);
  const data = await res.json();
  return data.content || "";
}

export async function fetchIndexFileIndex(repoId: string): Promise<IndexFileIndexResult> {
  const res = await fetch(`${API}/index/${repoId}/files`);
  if (!res.ok) {
    const err = res.status === 404 ? "Index not found" : `Failed to load files (${res.status})`;
    return { files: [], statsByFile: {}, ok: false, error: err };
  }
  const data = await res.json();
  return {
    files: data.files || [],
    statsByFile: data.stats_by_file || {},
    ok: true,
  };
}

export async function fetchFlows(repoId: string): Promise<FlowIndexResponse> {
  const res = await fetch(`${API}/index/${repoId}/flows`);
  if (!res.ok) {
    return { repo_id: repoId, analyzed: false, generated_at: null, flows: [] };
  }
  return res.json();
}

export async function fetchFlowDetail(repoId: string, flowId: string) {
  const res = await fetch(`${API}/index/${repoId}/flows/${flowId}`);
  if (!res.ok) throw new Error(`Failed to load flow (${res.status})`);
  return res.json();
}

export async function fetchFlowChart(repoId: string, flowId: string) {
  const res = await fetch(`${API}/index/${repoId}/flows/${flowId}/chart`);
  if (!res.ok) throw new Error(`Failed to load flow chart (${res.status})`);
  return res.json();
}

export async function fetchFlowEvidence(repoId: string, flowId: string) {
  const res = await fetch(`${API}/index/${repoId}/flows/${flowId}/evidence`);
  if (!res.ok) throw new Error(`Failed to load flow evidence (${res.status})`);
  return res.json();
}

export async function* analyzeFlows(repoId: string): AsyncGenerator<Record<string, unknown>> {
  yield* streamSSE(`${API}/index/${repoId}/flows/analyze`, {});
}

/** @deprecated use fetchIndexFileIndex */
export async function fetchIndexFiles(repoId: string): Promise<string[]> {
  const { files } = await fetchIndexFileIndex(repoId);
  return files;
}

export async function fetchIndexStatus(repoId: string) {
  const res = await fetch(`${API}/index/${repoId}/status`);
  return res.json();
}
