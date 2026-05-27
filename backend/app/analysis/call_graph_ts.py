from __future__ import annotations

import re

from app.analysis.graph_models import GraphEdge
from app.analysis.inventory import RepoInventory


CALL_RE = re.compile(r"\b([A-Za-z_$][\w$]*)\s*\(")
FETCH_RE = re.compile(r"\bfetch\s*\(\s*['\"]([^'\"]+)['\"]")
IGNORED = {"if", "for", "while", "switch", "return", "map", "filter", "reduce", "setTimeout", "console"}


def extract_ts_call_edges(inventory: RepoInventory, symbols: dict) -> list[GraphEdge]:
    edges: list[GraphEdge] = []
    route_files = {f: inv for f, inv in inventory.files.items() if inv.category == "api"}
    route_by_tail = {"/" + f.split("/app/")[-1].replace("/route.ts", "").replace("/route.js", ""): f for f in route_files}

    for chunk in inventory.all_chunks:
        if chunk.language not in {"javascript", "typescript", "tsx", "jsx"}:
            continue
        for m in CALL_RE.finditer(chunk.content):
            name = m.group(1)
            if name in IGNORED or name == chunk.symbol_name:
                continue
            targets = [n for n in symbols.get(name, []) if n.file_path != chunk.file_path]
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
                        confidence=0.72,
                        start_line=line,
                        end_line=line,
                        snippet=snippet,
                        evidence=f"{chunk.symbol_name or chunk.file_path} calls {name}()",
                    )
                )
        for m in FETCH_RE.finditer(chunk.content):
            route = m.group(1)
            target_file = _match_route(route, route_by_tail)
            if not target_file:
                continue
            line = chunk.start_line + chunk.content[: m.start()].count("\n")
            edges.append(
                GraphEdge(
                    source_file=chunk.file_path,
                    target_file=target_file,
                    edge_type="api_call",
                    source_symbol=chunk.symbol_name,
                    confidence=0.84,
                    start_line=line,
                    end_line=line,
                    snippet=_line_at(chunk.content, line - chunk.start_line + 1),
                    evidence=f"fetches {route}",
                )
            )
    return edges


def _match_route(route: str, route_by_tail: dict[str, str]) -> str | None:
    normalized = route.split("?")[0].rstrip("/") or "/"
    for tail, file_path in route_by_tail.items():
        if normalized.endswith(tail.rstrip("/")):
            return file_path
    return None


def _line_at(content: str, one_based_line: int) -> str:
    lines = content.splitlines()
    if 1 <= one_based_line <= len(lines):
        return lines[one_based_line - 1].strip()
    return ""
