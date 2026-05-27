from __future__ import annotations

import re
from datetime import datetime, timezone

from pydantic import BaseModel, Field


MAX_FLOWS = 20
MAX_STEPS_PER_FLOW = 12


class FlowEdge(BaseModel):
    source_order: int
    target_order: int
    label: str = ""
    evidence: str | None = None
    edge_type: str = "inferred"
    confidence: float = 0.5
    source_file: str | None = None
    target_file: str | None = None
    source_symbol: str | None = None
    target_symbol: str | None = None
    start_line: int | None = None
    end_line: int | None = None
    snippet: str = ""


class FlowTrigger(BaseModel):
    trigger_type: str = "unknown"
    label: str = ""
    file_path: str | None = None
    symbol_name: str | None = None
    route: str | None = None
    method: str | None = None
    line: int | None = None


class FlowArtifact(BaseModel):
    artifact_type: str = "unknown"
    name: str = ""
    file_path: str | None = None
    description: str = ""


class FlowGap(BaseModel):
    gap_type: str = "unknown"
    message: str
    file_path: str | None = None
    severity: str = "info"


class FlowStep(BaseModel):
    order: int
    file_path: str
    symbol_name: str | None = None
    start_line: int | None = None
    end_line: int | None = None
    explanation: str = ""
    step_type: str = "unknown"
    code_snippet: str = ""
    evidence_chunk_id: str | None = None
    imports_next: bool = False
    explanation_short: str = ""
    explanation_detailed: str = ""
    why: str = ""
    inputs: list[str] = Field(default_factory=list)
    outputs: list[str] = Field(default_factory=list)
    confidence: float = 0.5
    gaps: list[FlowGap] = Field(default_factory=list)


class Flow(BaseModel):
    id: str
    name: str
    summary: str
    steps: list[FlowStep] = Field(default_factory=list)
    category: str = "unknown"
    confidence: float = 0.5
    entrypoints: list[str] = Field(default_factory=list)
    edges: list[FlowEdge] = Field(default_factory=list)
    mermaid: str = ""
    triggers: list[FlowTrigger] = Field(default_factory=list)
    artifacts: list[FlowArtifact] = Field(default_factory=list)
    gaps: list[FlowGap] = Field(default_factory=list)
    evidence: list[FlowEdge] = Field(default_factory=list)


class FlowIndex(BaseModel):
    repo_id: str
    generated_at: str
    flows: list[Flow] = Field(default_factory=list)
    candidates: list[Flow] = Field(default_factory=list)

    @staticmethod
    def empty(repo_id: str) -> FlowIndex:
        return FlowIndex(
            repo_id=repo_id,
            generated_at=datetime.now(timezone.utc).isoformat(),
            flows=[],
        )


def slugify_flow_id(name: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", name.strip().lower()).strip("_")
    return s[:64] or "flow"
