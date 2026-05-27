from __future__ import annotations

from app.agent.models import ToolSource
from app.analysis.flow_discovery import discover_flows
from app.analysis.flow_store import load_flows
from app.analysis.import_graph import build_import_graph
from app.config import Settings, get_settings
from app.ingestion.repo_loader import get_repo_root
from app.retrieval import bm25_store
from app.retrieval.retriever import retrieve_scored_documents
from app.utils.path_guard import resolve_repo_file


def _source_from_chunk(
    chunk,
    source_id: int,
    *,
    score: float = 0.75,
    tool_name: str,
) -> ToolSource:
    return ToolSource(
        id=source_id,
        file_path=chunk.file_path,
        start_line=chunk.start_line,
        end_line=chunk.end_line,
        symbol_name=chunk.symbol_name,
        score=score,
        content=chunk.content,
        preview=chunk.content[:200].replace("\n", " "),
        tool_name=tool_name,
        evidence_chunk_id=chunk.id,
    )


async def _chunk_map(repo_id: str, settings: Settings) -> dict:
    data = await bm25_store.load_bm25_async(repo_id, settings)
    return data.get("chunks", {}) if data else {}


async def search_codebase(
    repo_id: str,
    query: str,
    settings: Settings | None = None,
    *,
    focus_files: list[str] | None = None,
    k: int | None = None,
    start_id: int = 1,
) -> list[ToolSource]:
    settings = settings or get_settings()
    scored = await retrieve_scored_documents(
        repo_id,
        query,
        settings,
        focus_files=focus_files,
        expand_context=False,
    )
    if k:
        scored = scored[:k]
    out: list[ToolSource] = []
    for i, s in enumerate(scored, start=start_id):
        doc = s.document
        out.append(
            ToolSource(
                id=i,
                file_path=doc.metadata.get("file_path", ""),
                start_line=int(doc.metadata.get("start_line") or 1),
                end_line=int(doc.metadata.get("end_line") or 1),
                symbol_name=doc.metadata.get("symbol_name"),
                score=float(s.score),
                content=doc.page_content,
                preview=doc.page_content[:200].replace("\n", " "),
                tool_name="search_codebase",
                evidence_chunk_id=doc.metadata.get("chunk_id"),
            )
        )
    return out


def read_snippet(
    repo_id: str,
    file_path: str,
    start_line: int,
    end_line: int,
    settings: Settings | None = None,
    *,
    source_id: int = 1,
) -> ToolSource:
    settings = settings or get_settings()
    repo_root = get_repo_root(repo_id, settings)
    resolved = resolve_repo_file(repo_root, file_path)
    lines = resolved.read_text(encoding="utf-8", errors="replace").splitlines()
    start = max(1, start_line)
    end = max(start, end_line)
    content = "\n".join(lines[start - 1 : end])
    return ToolSource(
        id=source_id,
        file_path=file_path,
        start_line=start,
        end_line=end,
        score=0.9,
        content=content,
        preview=content[:200].replace("\n", " "),
        tool_name="read_snippet",
    )


async def list_files(
    repo_id: str,
    settings: Settings | None = None,
    *,
    filter_text: str | None = None,
) -> list[str]:
    settings = settings or get_settings()
    chunks = await _chunk_map(repo_id, settings)
    files = sorted({c.file_path for c in chunks.values()})
    if filter_text:
        needle = filter_text.lower()
        files = [f for f in files if needle in f.lower()]
    return files


async def expand_file_context(
    repo_id: str,
    file_path: str,
    settings: Settings | None = None,
    *,
    limit: int = 12,
    start_id: int = 1,
) -> list[ToolSource]:
    settings = settings or get_settings()
    chunks = await _chunk_map(repo_id, settings)
    matches = [
        c for c in chunks.values()
        if c.file_path == file_path or c.file_path.endswith(file_path)
    ]
    matches.sort(key=lambda c: (c.file_path, c.start_line))
    return [
        _source_from_chunk(c, start_id + i, score=0.88, tool_name="expand_file_context")
        for i, c in enumerate(matches[:limit])
    ]


async def find_symbol(
    repo_id: str,
    symbol_name: str,
    settings: Settings | None = None,
    *,
    limit: int = 12,
    start_id: int = 1,
) -> list[ToolSource]:
    settings = settings or get_settings()
    chunks = await _chunk_map(repo_id, settings)
    needle = symbol_name.lower()
    matches = [
        c for c in chunks.values()
        if needle in (c.symbol_name or "").lower()
    ]
    matches.sort(key=lambda c: (c.file_path, c.start_line))
    return [
        _source_from_chunk(c, start_id + i, score=0.92, tool_name="find_symbol")
        for i, c in enumerate(matches[:limit])
    ]


async def get_file_symbols(
    repo_id: str,
    file_path: str,
    settings: Settings | None = None,
) -> list[dict]:
    settings = settings or get_settings()
    chunks = await _chunk_map(repo_id, settings)
    symbols = [
        {
            "file_path": c.file_path,
            "symbol_name": c.symbol_name,
            "node_type": c.node_type,
            "start_line": c.start_line,
            "end_line": c.end_line,
        }
        for c in chunks.values()
        if c.file_path == file_path or c.file_path.endswith(file_path)
    ]
    return sorted(symbols, key=lambda x: int(x["start_line"]))


def get_import_neighbors(
    repo_id: str,
    file_path: str,
    settings: Settings | None = None,
) -> dict:
    settings = settings or get_settings()
    repo_root = get_repo_root(repo_id, settings)
    graph = build_import_graph(repo_root, settings)
    imports = sorted(graph.get(file_path, set()))
    importers = sorted(src for src, dsts in graph.items() if file_path in dsts)
    return {"file_path": file_path, "imports": imports, "importers": importers}


async def discover_or_read_flows(repo_id: str, settings: Settings | None = None) -> dict:
    settings = settings or get_settings()
    cached = load_flows(repo_id, settings)
    if not cached:
        cached = await discover_flows(repo_id, settings)
    return cached.model_dump()


def get_flow(repo_id: str, flow_id: str, settings: Settings | None = None) -> dict | None:
    settings = settings or get_settings()
    cached = load_flows(repo_id, settings)
    if not cached:
        return None
    for flow in cached.flows:
        if flow.id == flow_id:
            return flow.model_dump()
    return None
