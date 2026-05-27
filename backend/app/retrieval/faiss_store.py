from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException
from langchain_community.vectorstores import FAISS

from app.config import Settings, get_settings
from app.models import CodeChunk
from app.retrieval.embeddings import build_embeddings, embedding_dimension, get_embeddings

_index_cache: dict[str, FAISS] = {}


def _index_dir_candidates(repo_id: str, settings: Settings) -> list[Path]:
    """Primary indices dir plus legacy backend/data/indices from older runs."""
    backend_root = Path(__file__).resolve().parents[2]
    legacy_indices = backend_root / "data" / "indices" / repo_id
    primary = settings.indices_dir / repo_id
    out: list[Path] = []
    for path in (primary, legacy_indices):
        if path not in out:
            out.append(path)
    return out


def _dir_has_index_artifacts(path: Path) -> bool:
    if not path.is_dir():
        return False
    return (path / "bm25.pkl").exists() or any(path.glob("*.faiss")) or (path / "index.faiss").exists()


def resolve_index_dir(repo_id: str, settings: Settings) -> Path | None:
    for candidate in _index_dir_candidates(repo_id, settings):
        if _dir_has_index_artifacts(candidate):
            return candidate
    return None


def index_dir(repo_id: str, settings: Settings) -> Path:
    found = resolve_index_dir(repo_id, settings)
    if found:
        return found
    return settings.indices_dir / repo_id


def save_metadata(
    repo_id: str,
    chunk_count: int,
    settings: Settings,
    embeddings_model: str,
    embedding_dim: int,
    repo_root: Path | None = None,
) -> None:
    root = repo_root or (settings.repos_dir / repo_id)
    meta = {
        "repo_id": repo_id,
        "chunk_count": chunk_count,
        "last_ingest": datetime.now(timezone.utc).isoformat(),
        "index_path": str(index_dir(repo_id, settings)),
        "repo_root": str(root.resolve()),
        "embedding_model": embeddings_model,
        "embedding_dim": embedding_dim,
        "embedding_provider": settings.embedding_provider,
    }
    (index_dir(repo_id, settings) / "metadata.json").write_text(
        json.dumps(meta, indent=2), encoding="utf-8"
    )


def load_metadata(repo_id: str, settings: Settings) -> dict | None:
    path = index_dir(repo_id, settings) / "metadata.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def bm25_exists(repo_id: str, settings: Settings) -> bool:
    resolved = resolve_index_dir(repo_id, settings)
    return resolved is not None and (resolved / "bm25.pkl").exists()


def faiss_exists(repo_id: str, settings: Settings) -> bool:
    resolved = resolve_index_dir(repo_id, settings)
    if not resolved:
        return False
    return any(resolved.glob("*.faiss")) or (resolved / "index.faiss").exists()


def index_is_ready(repo_id: str, settings: Settings | None = None) -> bool:
    """True when BM25 or FAISS artifacts exist for this repo."""
    settings = settings or get_settings()
    return resolve_index_dir(repo_id, settings) is not None


def repair_metadata_from_bm25(repo_id: str, settings: Settings | None = None) -> dict | None:
    """Rebuild metadata.json from bm25.pkl when missing (e.g. partial ingest)."""
    settings = settings or get_settings()
    if load_metadata(repo_id, settings):
        return load_metadata(repo_id, settings)
    import pickle

    resolved = resolve_index_dir(repo_id, settings)
    if not resolved:
        return None
    path = resolved / "bm25.pkl"
    if not path.exists():
        return None
    with path.open("rb") as f:
        data = pickle.load(f)
    chunks = data.get("chunks") or {}
    if not chunks:
        return None
    embeddings = build_embeddings(settings)
    dim = embedding_dimension(embeddings, settings.local_embedding_model)
    repo_root = settings.repos_dir / repo_id
    save_metadata(
        repo_id,
        len(chunks),
        settings,
        settings.local_embedding_model,
        dim,
        repo_root=repo_root if repo_root.exists() else None,
    )
    return load_metadata(repo_id, settings)


def _assert_index_compatible(meta: dict, settings: Settings) -> None:
    stored_model = meta.get("embedding_model")
    if stored_model and stored_model != settings.local_embedding_model:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Index was built with {stored_model!r} but "
                f"LOCAL_EMBEDDING_MODEL is {settings.local_embedding_model!r}. Re-ingest required."
            ),
        )


def build_and_save_index(
    chunks: list[CodeChunk],
    repo_id: str,
    settings: Settings,
    repo_root: Path | None = None,
) -> FAISS:
    from langchain_core.documents import Document

    docs = [
        Document(
            page_content=c.content,
            metadata={
                "chunk_id": c.id,
                "file_path": c.file_path,
                "start_line": c.start_line,
                "end_line": c.end_line,
                "node_type": c.node_type,
                "symbol_name": c.symbol_name,
                "language": c.language,
            },
        )
        for c in chunks
    ]
    embeddings = build_embeddings(settings)
    dim = embedding_dimension(embeddings, settings.local_embedding_model)
    store = FAISS.from_documents(docs, embeddings)
    dest = index_dir(repo_id, settings)
    dest.mkdir(parents=True, exist_ok=True)
    store.save_local(str(dest))
    save_metadata(
        repo_id,
        len(chunks),
        settings,
        settings.local_embedding_model,
        dim,
        repo_root=repo_root,
    )
    _index_cache[repo_id] = store
    return store


def load_index(repo_id: str, settings: Settings | None = None) -> FAISS:
    settings = settings or get_settings()
    if repo_id in _index_cache:
        return _index_cache[repo_id]
    dest = index_dir(repo_id, settings)
    if not dest.exists():
        raise FileNotFoundError(f"No index for repo_id={repo_id}")

    meta = load_metadata(repo_id, settings)
    if meta:
        _assert_index_compatible(meta, settings)

    embeddings = get_embeddings(settings)
    store = FAISS.load_local(
        str(dest),
        embeddings,
        allow_dangerous_deserialization=True,
    )
    _index_cache[repo_id] = store
    return store
