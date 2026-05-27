from __future__ import annotations

import math
from functools import lru_cache

from langchain_core.documents import Document

from app.config import Settings, get_settings


def display_similarity(score: float) -> float:
    """Map reranker logit or hybrid score to 0–1 for UI."""
    if 0 <= score <= 1.0:
        return float(score)
    # Cross-encoder logits (typical range ~-10..+10)
    x = max(-20.0, min(20.0, score))
    return round(1.0 / (1.0 + math.exp(-x)), 4)

_reranker = None


@lru_cache(maxsize=1)
def _load_cross_encoder(model_name: str):
    from sentence_transformers import CrossEncoder

    return CrossEncoder(model_name)


def rerank_documents(
    question: str,
    docs: list[Document],
    top_k: int,
    settings: Settings | None = None,
) -> list[tuple[Document, float]]:
    settings = settings or get_settings()
    if not docs:
        return []
    if not settings.reranker_enabled or len(docs) <= 1:
        return [(d, 1.0 - i * 0.01) for i, d in enumerate(docs[:top_k])]

    global _reranker
    if _reranker is None:
        _reranker = _load_cross_encoder(settings.reranker_model)

    pairs = [(question, d.page_content[:4000]) for d in docs]
    scores = _reranker.predict(pairs)
    ranked = sorted(zip(docs, scores), key=lambda x: -float(x[1]))
    return [(d, display_similarity(float(s))) for d, s in ranked[:top_k]]
