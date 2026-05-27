from __future__ import annotations

from collections import defaultdict

from app.analysis.graph_models import GraphNode
from app.analysis.inventory import RepoInventory


def build_symbol_index(inventory: RepoInventory) -> dict[str, list[GraphNode]]:
    symbols: dict[str, list[GraphNode]] = defaultdict(list)
    for chunk in inventory.all_chunks:
        symbol = (chunk.symbol_name or "").strip()
        if not symbol:
            continue
        node = GraphNode(
            file_path=chunk.file_path,
            symbol_name=symbol,
            start_line=chunk.start_line,
            end_line=chunk.end_line,
        )
        symbols[symbol].append(node)
        symbols[f"{chunk.file_path}:{symbol}"].append(node)
    return dict(symbols)
