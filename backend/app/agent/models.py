from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ToolSource:
    id: int
    file_path: str
    start_line: int
    end_line: int
    symbol_name: str | None = None
    score: float = 0.0
    content: str = ""
    preview: str = ""
    tool_name: str = ""
    evidence_chunk_id: str | None = None

    def to_public_dict(self) -> dict:
        return {
            "id": self.id,
            "file_path": self.file_path,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "symbol_name": self.symbol_name,
            "score": round(float(self.score), 4),
            "preview": self.preview or self.content[:200].replace("\n", " "),
            "retrieval_rank": self.id,
            "tool_name": self.tool_name,
            "evidence_chunk_id": self.evidence_chunk_id,
        }


@dataclass
class ToolCallRecord:
    tool_name: str
    args: dict
    result_count: int = 0
    summary: str = ""

    def to_dict(self) -> dict:
        return {
            "tool_name": self.tool_name,
            "args": self.args,
            "result_count": self.result_count,
            "summary": self.summary,
        }


@dataclass
class EvidenceGrade:
    confidence: float
    is_sufficient: bool
    reason: str
    suggested_query: str | None = None
    suggested_focus_files: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "confidence": round(float(self.confidence), 4),
            "is_sufficient": self.is_sufficient,
            "reason": self.reason,
            "suggested_query": self.suggested_query,
            "suggested_focus_files": self.suggested_focus_files,
        }


@dataclass
class AgentState:
    repo_id: str
    question: str
    history: list[dict] = field(default_factory=list)
    plan: list[str] = field(default_factory=list)
    tool_calls: list[ToolCallRecord] = field(default_factory=list)
    sources: list[ToolSource] = field(default_factory=list)
    observations: list[str] = field(default_factory=list)
    confidence: float = 0.0
    answer: str = ""
