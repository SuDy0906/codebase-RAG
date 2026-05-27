from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GraphNode:
    file_path: str
    symbol_name: str | None = None
    start_line: int | None = None
    end_line: int | None = None


@dataclass(frozen=True)
class GraphEdge:
    source_file: str
    target_file: str
    edge_type: str
    source_symbol: str | None = None
    target_symbol: str | None = None
    confidence: float = 0.5
    start_line: int | None = None
    end_line: int | None = None
    snippet: str = ""
    evidence: str = ""

    @property
    def key(self) -> tuple[str, str, str, str | None, str | None]:
        return (
            self.source_file,
            self.target_file,
            self.edge_type,
            self.source_symbol,
            self.target_symbol,
        )


@dataclass
class CodeGraph:
    symbols: dict[str, list[GraphNode]]
    edges: list[GraphEdge]

    def outgoing(self, file_path: str) -> list[GraphEdge]:
        return [e for e in self.edges if e.source_file == file_path]

    def between(self, source_file: str, target_file: str) -> list[GraphEdge]:
        return [e for e in self.edges if e.source_file == source_file and e.target_file == target_file]
