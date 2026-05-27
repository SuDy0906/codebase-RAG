from __future__ import annotations

import re

from app.analysis.call_graph_go import extract_go_call_edges
from app.analysis.call_graph_py import extract_python_call_edges
from app.analysis.call_graph_ts import extract_ts_call_edges
from app.analysis.entrypoints import EntryPoint
from app.analysis.graph_models import CodeGraph, GraphEdge
from app.analysis.import_graph import ImportGraph
from app.analysis.inventory import RepoInventory
from app.analysis.symbol_graph import build_symbol_index


DATA_READ_RE = re.compile(r"\b(open|read_text|load|select|query|similarity_search|retrieve)\s*\(", re.IGNORECASE)
DATA_WRITE_RE = re.compile(r"\b(write_text|save|insert|upsert|add|commit|dump|pickle\.dump)\s*\(", re.IGNORECASE)
EVENT_RE = re.compile(r"\b(addEventListener|onClick|onSubmit|chrome\.\w+\.on\w+)\b")


def build_code_graph(
    inventory: RepoInventory,
    import_graph: ImportGraph,
    entrypoints: list[EntryPoint],
) -> CodeGraph:
    symbols = build_symbol_index(inventory)
    edges: list[GraphEdge] = []
    edges.extend(_import_edges(inventory, import_graph))
    edges.extend(_route_edges(entrypoints))
    edges.extend(_data_and_event_edges(inventory))
    edges.extend(extract_python_call_edges(inventory, symbols))
    edges.extend(extract_ts_call_edges(inventory, symbols))
    edges.extend(extract_go_call_edges(inventory, symbols))
    return CodeGraph(symbols=symbols, edges=_dedupe(edges))


def _import_edges(inventory: RepoInventory, import_graph: ImportGraph) -> list[GraphEdge]:
    edges: list[GraphEdge] = []
    known = set(inventory.files)
    for source, targets in import_graph.items():
        if source not in known:
            continue
        for target in targets:
            if target not in known:
                continue
            edges.append(
                GraphEdge(
                    source_file=source,
                    target_file=target,
                    edge_type="import",
                    confidence=0.65,
                    evidence=f"{source} imports {target}",
                )
            )
    return edges


def _route_edges(entrypoints: list[EntryPoint]) -> list[GraphEdge]:
    edges: list[GraphEdge] = []
    for e in entrypoints:
        if e.kind not in {"api_route", "page", "middleware", "script", "extension_manifest", "extension_event"}:
            continue
        edges.append(
            GraphEdge(
                source_file=e.file_path,
                target_file=e.file_path,
                edge_type="route" if e.kind in {"api_route", "page", "middleware"} else "event",
                source_symbol=e.symbol_name,
                target_symbol=e.symbol_name,
                confidence=0.9,
                start_line=e.start_line,
                end_line=e.end_line,
                evidence=e.trigger_label or e.kind,
            )
        )
    return edges


def _data_and_event_edges(inventory: RepoInventory) -> list[GraphEdge]:
    edges: list[GraphEdge] = []
    for chunk in inventory.all_chunks:
        for edge_type, pattern in (
            ("data_read", DATA_READ_RE),
            ("data_write", DATA_WRITE_RE),
            ("event", EVENT_RE),
        ):
            for m in pattern.finditer(chunk.content):
                line = chunk.start_line + chunk.content[: m.start()].count("\n")
                edges.append(
                    GraphEdge(
                        source_file=chunk.file_path,
                        target_file=chunk.file_path,
                        edge_type=edge_type,
                        source_symbol=chunk.symbol_name,
                        target_symbol=chunk.symbol_name,
                        confidence=0.6,
                        start_line=line,
                        end_line=line,
                        snippet=_line_at(chunk.content, line - chunk.start_line + 1),
                        evidence=f"{edge_type.replace('_', ' ')} via {m.group(1) if m.groups() else m.group(0)}",
                    )
                )
    return edges


def _dedupe(edges: list[GraphEdge]) -> list[GraphEdge]:
    seen: set[tuple] = set()
    out: list[GraphEdge] = []
    for edge in edges:
        key = edge.key + (edge.start_line,)
        if key in seen:
            continue
        seen.add(key)
        out.append(edge)
    return out


def _line_at(content: str, one_based_line: int) -> str:
    lines = content.splitlines()
    if 1 <= one_based_line <= len(lines):
        return lines[one_based_line - 1].strip()
    return ""
