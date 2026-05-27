export type FlowStep = {
  order: number;
  file_path: string;
  symbol_name?: string | null;
  start_line?: number | null;
  end_line?: number | null;
  explanation: string;
  step_type?: string;
  code_snippet?: string;
  evidence_chunk_id?: string | null;
  imports_next?: boolean;
  explanation_short?: string;
  explanation_detailed?: string;
  why?: string;
  inputs?: string[];
  outputs?: string[];
  confidence?: number;
  gaps?: FlowGap[];
};

export type FlowEdge = {
  source_order: number;
  target_order: number;
  label?: string;
  evidence?: string | null;
  edge_type?: string;
  confidence?: number;
  source_file?: string | null;
  target_file?: string | null;
  source_symbol?: string | null;
  target_symbol?: string | null;
  start_line?: number | null;
  end_line?: number | null;
  snippet?: string;
};

export type FlowTrigger = {
  trigger_type: string;
  label: string;
  file_path?: string | null;
  symbol_name?: string | null;
  route?: string | null;
  method?: string | null;
  line?: number | null;
};

export type FlowArtifact = {
  artifact_type: string;
  name: string;
  file_path?: string | null;
  description?: string;
};

export type FlowGap = {
  gap_type: string;
  message: string;
  file_path?: string | null;
  severity?: string;
};

export type Flow = {
  id: string;
  name: string;
  summary: string;
  steps: FlowStep[];
  category?: string;
  confidence?: number;
  entrypoints?: string[];
  edges?: FlowEdge[];
  mermaid?: string;
  triggers?: FlowTrigger[];
  artifacts?: FlowArtifact[];
  gaps?: FlowGap[];
  evidence?: FlowEdge[];
  step_count?: number;
  gap_count?: number;
  trigger?: FlowTrigger | null;
};

export type FlowIndexResponse = {
  repo_id: string;
  analyzed: boolean;
  generated_at: string | null;
  flows: Flow[];
};

export type FlowStepMeta = {
  order: number;
  explanation: string;
  symbol_name?: string | null;
};

export function flowHighlightMap(flow: Flow | null): Map<string, FlowStepMeta> {
  const map = new Map<string, FlowStepMeta>();
  if (!flow) return map;
  for (const step of flow.steps) {
    map.set(step.file_path, {
      order: step.order,
      explanation: step.explanation,
      symbol_name: step.symbol_name ?? undefined,
    });
  }
  return map;
}

export function folderPathsForFlow(flow: Flow | null): string[] {
  if (!flow) return [];
  const folders = new Set<string>();
  for (const step of flow.steps) {
    const parts = step.file_path.split("/");
    let built = "";
    for (let i = 0; i < parts.length - 1; i++) {
      built = built ? `${built}/${parts[i]}` : parts[i];
      folders.add(built);
    }
  }
  return [...folders];
}
