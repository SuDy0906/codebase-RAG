from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from fastapi import APIRouter, HTTPException

from app.api.schemas import IngestRequest
from app.config import get_settings
from app.ingestion.ast_chunker import chunk_repository
from app.ingestion.indexer import index_chunks
from app.ingestion.repo_loader import clone_or_use_path, scan_repository
from app.utils.sse import format_sse, sse_response
from app.utils.token_cost import estimate_job

router = APIRouter(prefix="/ingest", tags=["ingest"])


async def _ingest_events(source: str) -> AsyncIterator[str]:
    settings = get_settings()
    try:
        yield format_sse({"stage": "clone", "message": "Cloning repository...", "progress": 0.1})
        repo_root, repo_id = await asyncio.to_thread(clone_or_use_path, source, settings)

        yield format_sse({"stage": "chunk", "message": "Parsing AST chunks...", "progress": 0.35})
        scan = await asyncio.to_thread(scan_repository, repo_root, settings)
        chunks = await asyncio.to_thread(chunk_repository, repo_root, settings)
        stats = estimate_job(chunks, settings).to_dict()

        yield format_sse({
            "stage": "chunk",
            "message": f"Extracted {len(chunks)} chunks from {scan['file_count']} files",
            "progress": 0.55,
            "scan": scan,
            "token_stats": stats,
        })

        yield format_sse({"stage": "embed", "message": "Embedding and building index...", "progress": 0.7})
        await asyncio.to_thread(index_chunks, chunks, repo_id, settings, repo_root)

        if settings.analyze_flows_on_ingest:
            yield format_sse({"stage": "flows", "message": "Analyzing codebase flows...", "progress": 0.9})
            from app.analysis.flow_discovery import discover_flows

            await discover_flows(repo_id, settings)

        yield format_sse({
            "stage": "done",
            "message": "Index ready",
            "progress": 1.0,
            "repo_id": repo_id,
            "token_stats": stats,
            "scan": scan,
        })
    except Exception as e:
        yield format_sse({"stage": "error", "message": str(e), "progress": 0.0})


@router.post("")
async def ingest_repo(body: IngestRequest):
    return sse_response(_ingest_events(body.source))


@router.post("/estimate")
async def estimate_ingest(body: IngestRequest):
    settings = get_settings()
    try:
        repo_root, repo_id = await asyncio.to_thread(clone_or_use_path, body.source, settings)
        scan = await asyncio.to_thread(scan_repository, repo_root, settings)
        chunks = await asyncio.to_thread(chunk_repository, repo_root, settings)
        stats = estimate_job(chunks, settings).to_dict()
        return {"repo_id": repo_id, "scan": scan, "token_stats": stats, "chunk_count": len(chunks)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
