from fastapi import APIRouter, HTTPException, Query

from app.config import get_settings
from app.retrieval import bm25_store
from app.retrieval.faiss_store import index_is_ready, load_metadata, repair_metadata_from_bm25
from app.utils.path_guard import resolve_repo_file

router = APIRouter(tags=["index"])


@router.get("/health")
def health():
    settings = get_settings()
    return {"status": "ok", "data_dir": str(settings.data_dir)}


@router.get("/index/{repo_id}/status")
def index_status(repo_id: str):
    settings = get_settings()
    meta = load_metadata(repo_id, settings) or repair_metadata_from_bm25(repo_id, settings)
    if not meta and not index_is_ready(repo_id, settings):
        return {"repo_id": repo_id, "indexed": False}
    if not meta:
        return {"repo_id": repo_id, "indexed": True, "chunk_count": None}
    return {"repo_id": repo_id, "indexed": True, **meta}


@router.get("/index/{repo_id}/files")
async def index_files(repo_id: str):
    from app.utils.file_tree import stats_by_file_from_chunks

    settings = get_settings()
    if not index_is_ready(repo_id, settings):
        raise HTTPException(status_code=404, detail="Index not found")
    repair_metadata_from_bm25(repo_id, settings)
    data = await bm25_store.load_bm25_async(repo_id, settings)
    if not data:
        return {"repo_id": repo_id, "files": [], "stats_by_file": {}}
    chunks = data.get("chunks", {})
    paths = sorted({c.file_path for c in chunks.values()})
    stats = stats_by_file_from_chunks(chunks)
    return {"repo_id": repo_id, "files": paths, "stats_by_file": stats}


@router.get("/snippet")
def get_snippet(
    repo_id: str = Query(...),
    file_path: str = Query(...),
    start_line: int = Query(..., ge=1),
    end_line: int = Query(..., ge=1),
):
    from app.ingestion.repo_loader import get_repo_root

    settings = get_settings()
    repo_root = get_repo_root(repo_id, settings)
    if not repo_root.exists():
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Repository not found")
    resolved = resolve_repo_file(repo_root, file_path)
    lines = resolved.read_text(encoding="utf-8", errors="replace").splitlines()
    snippet = "\n".join(lines[start_line - 1 : end_line])
    return {"file_path": file_path, "start_line": start_line, "end_line": end_line, "content": snippet}
