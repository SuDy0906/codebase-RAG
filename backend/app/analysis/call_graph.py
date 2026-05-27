from __future__ import annotations

import re
from pathlib import Path

from app.config import Settings, get_settings
from app.ingestion.repo_loader import iter_source_files

CallGraph = dict[str, set[str]]

_CALL_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(")


def build_call_graph(repo_root: Path, settings: Settings | None = None) -> CallGraph:
    """Lightweight static call inventory keyed by repo-relative file path."""
    settings = settings or get_settings()
    graph: CallGraph = {}
    for abs_path in iter_source_files(repo_root, settings):
        try:
            rel = abs_path.relative_to(repo_root).as_posix()
            source = abs_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        names = {
            m.group(1)
            for m in _CALL_RE.finditer(source)
            if m.group(1) not in {"if", "for", "while", "switch", "return"}
        }
        graph[rel] = names
    return graph
