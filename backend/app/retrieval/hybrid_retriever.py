from __future__ import annotations

from app.config import Settings, get_settings
from app.retrieval.embeddings import format_query
from app.retrieval.faiss_store import load_index


def distance_to_similarity(distance: float) -> float:
    """Convert FAISS L2 distance to a 0–1 similarity score."""
    return 1.0 / (1.0 + float(distance))


def dense_search_with_score(repo_id: str, query: str, k: int, settings: Settings):
    store = load_index(repo_id, settings)
    formatted = format_query(query, settings.local_embedding_model)
    return store.similarity_search_with_score(formatted, k=k)


def filter_by_min_score(
    hits: list[tuple],
    min_score: float,
) -> list[tuple]:
    if min_score <= 0:
        return hits
    out = []
    for doc, dist in hits:
        sim = distance_to_similarity(dist)
        if sim >= min_score:
            out.append((doc, dist))
    return out


def rrf_fuse(rank_lists: list[list[str]], k: int = 60, top_n: int = 8) -> list[str]:
    scores: dict[str, float] = {}
    for ranked in rank_lists:
        for rank, doc_id in enumerate(ranked):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank + 1)
    return [doc_id for doc_id, _ in sorted(scores.items(), key=lambda x: -x[1])[:top_n]]
