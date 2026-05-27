from __future__ import annotations

import asyncio
import pickle
from pathlib import Path

from rank_bm25 import BM25Okapi

from app.config import Settings, get_settings
from app.models import CodeChunk


def sparse_text(chunk: CodeChunk) -> str:
    first_line = chunk.content.split("\n", 1)[0][:120]
    return f"{chunk.symbol_name} {chunk.node_type} {chunk.file_path} {first_line}"


def build_bm25(chunks: list[CodeChunk]) -> tuple[BM25Okapi, list[str]]:
    corpus = [sparse_text(c).lower().split() for c in chunks]
    ids = [c.id for c in chunks]
    return BM25Okapi(corpus), ids


def save_bm25(chunks: list[CodeChunk], repo_id: str, settings: Settings) -> None:
    from app.retrieval.faiss_store import index_dir

    bm25, ids = build_bm25(chunks)
    path = index_dir(repo_id, settings) / "bm25.pkl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as f:
        pickle.dump({"bm25": bm25, "ids": ids, "chunks": {c.id: c for c in chunks}}, f)


async def load_bm25_async(repo_id: str, settings: Settings) -> dict:
    from app.retrieval.faiss_store import resolve_index_dir

    resolved = resolve_index_dir(repo_id, settings)
    if not resolved:
        return {}
    path = resolved / "bm25.pkl"
    if not path.exists():
        return {}

    def _load():
        with path.open("rb") as f:
            return pickle.load(f)

    return await asyncio.to_thread(_load)
