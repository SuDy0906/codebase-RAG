import type { Flow } from "./flows";
import { edgeKey } from "./mindMapLayout";

/** Folder paths from root to file (exclusive of file). */
export function ancestorChain(filePath: string): string[] {
  const parts = filePath.replace(/\\/g, "/").split("/");
  const chain: string[] = [];
  let built = "";
  for (let i = 0; i < parts.length - 1; i++) {
    built = built ? `${built}/${parts[i]}` : parts[i];
    chain.push(built);
  }
  return chain;
}

/** Tree edges on the path root → file for each flow step. */
export function glowEdgesForFlow(flow: Flow | null): Set<string> {
  const keys = new Set<string>();
  if (!flow) return keys;

  for (const step of flow.steps) {
    const parts = step.file_path.replace(/\\/g, "/").split("/");
    let parent = "";
    for (let i = 0; i < parts.length; i++) {
      const id = i === parts.length - 1 ? step.file_path : parts.slice(0, i + 1).join("/");
      if (parent) keys.add(edgeKey(parent, id));
      parent = id;
    }
  }
  return keys;
}

/** All folder + file node ids touched by any flow step. */
export function nodesOnFlowPath(flow: Flow | null): Set<string> {
  const ids = new Set<string>();
  if (!flow) return ids;
  for (const step of flow.steps) {
    const normalized = step.file_path.replace(/\\/g, "/");
    const parts = normalized.split("/");
    let built = "";
    for (let i = 0; i < parts.length; i++) {
      built = i === 0 ? parts[0]! : `${built}/${parts[i]!}`;
      ids.add(built);
    }
  }
  return ids;
}

/** Cross-file flow connectors (step N → step N+1) for animated arcs. */
export function flowStepPairs(flow: Flow | null): { from: string; to: string; label?: string }[] {
  if (!flow || flow.steps.length < 2) return [];
  const sorted = [...flow.steps].sort((a, b) => a.order - b.order);
  const pairs: { from: string; to: string; label?: string }[] = [];
  for (let i = 0; i < sorted.length - 1; i++) {
    const edge = flow.edges?.find(
      (e) => e.source_order === sorted[i].order && e.target_order === sorted[i + 1].order
    );
    pairs.push({ from: sorted[i].file_path, to: sorted[i + 1].file_path, label: edge?.label || edge?.edge_type });
  }
  return pairs;
}
