from __future__ import annotations

import re

from app.analysis.graph_models import GraphEdge
from app.analysis.inventory import RepoInventory


CALL_RE = re.compile(r"\b([A-Za-z_][\w]*)\s*\(")
IGNORED = {"if", "for", "while", "return", "with", "print", "len", "str", "int", "float", "dict", "list", "set"}


def extract_python_call_edges(inventory: RepoInventory, symbols: dict) -> list[GraphEdge]:
    edges: list[GraphEdge] = []
    for chunk in inventory.all_chunks:
        if chunk.language != "python":
            continue
        for m in CALL_RE.finditer(chunk.content):
            name = m.group(1)
            if name in IGNORED or name == chunk.symbol_name:
                continue
            targets = [n for n in symbols.get(name, []) if n.file_path != chunk.file_path]
            if not targets:
                continue
            line = chunk.start_line + chunk.content[: m.start()].count("\n")
            snippet = _line_at(chunk.content, line - chunk.start_line + 1)
            for target in targets[:3]:
                edges.append(
                    GraphEdge(
                        source_file=chunk.file_path,
                        target_file=target.file_path,
                        edge_type="call",
                        source_symbol=chunk.symbol_name,
                        target_symbol=target.symbol_name,
                        confidence=0.78,
                        start_line=line,
                        end_line=line,
                        snippet=snippet,
                        evidence=f"{chunk.symbol_name or chunk.file_path} calls {name}()",
                    )
                )
    return edges


def _line_at(content: str, one_based_line: int) -> str:
    lines = content.splitlines()
    if 1 <= one_based_line <= len(lines):
        return lines[one_based_line - 1].strip()
    return ""
