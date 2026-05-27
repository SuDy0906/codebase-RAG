from __future__ import annotations

from pathlib import Path

from app.config import Settings, get_settings
from app.ingestion.ast_chunker import chunk_repository
from app.models import CodeChunk
from app.retrieval import bm25_store
from app.retrieval.faiss_store import build_and_save_index
from app.utils.token_cost import JobTokenStats, estimate_job


def index_chunks(
    chunks: list[CodeChunk],
    repo_id: str,
    settings: Settings | None = None,
    repo_root: Path | None = None,
) -> JobTokenStats:
    settings = settings or get_settings()
    if not chunks:
        raise ValueError("No chunks to index")
    root = repo_root or (settings.repos_dir / repo_id)
    build_and_save_index(chunks, repo_id, settings, repo_root=root)
    bm25_store.save_bm25(chunks, repo_id, settings)
    return estimate_job(chunks, settings)


def index_repository(
    repo_root: Path, repo_id: str, settings: Settings | None = None
) -> tuple[list[CodeChunk], JobTokenStats]:
    settings = settings or get_settings()
    chunks = chunk_repository(repo_root, settings)
    stats = index_chunks(chunks, repo_id, settings, repo_root=repo_root)
    return chunks, stats
