from __future__ import annotations

from functools import lru_cache

from langchain_core.embeddings import Embeddings
from langchain_huggingface import HuggingFaceEmbeddings

from app.config import Settings, get_settings

BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

KNOWN_EMBEDDING_DIMS: dict[str, int] = {
    "BAAI/bge-small-en-v1.5": 384,
    "BAAI/bge-large-en-v1.5": 1024,
    "mixedbread-ai/mxbai-embed-large-v1": 1024,
    "nomic-ai/nomic-embed-text-v1.5": 768,
}


def uses_bge_query_prefix(model_name: str) -> bool:
    return "bge" in model_name.lower()


def format_query(question: str, model_name: str | None = None) -> str:
    model_name = model_name or get_settings().local_embedding_model
    if uses_bge_query_prefix(model_name):
        return f"{BGE_QUERY_PREFIX}{question}"
    return question


def build_embeddings(settings: Settings | None = None) -> HuggingFaceEmbeddings:
    settings = settings or get_settings()
    if settings.embedding_provider != "huggingface":
        raise ValueError(
            f"EMBEDDING_PROVIDER={settings.embedding_provider!r} not implemented; use huggingface"
        )

    model_kwargs: dict = {"device": settings.embedding_device}
    if "nomic" in settings.local_embedding_model.lower():
        model_kwargs["trust_remote_code"] = True

    return HuggingFaceEmbeddings(
        model_name=settings.local_embedding_model,
        model_kwargs=model_kwargs,
        encode_kwargs={"normalize_embeddings": True},
    )


@lru_cache
def get_embeddings_cached(model_name: str, device: str) -> Embeddings:
    model_kwargs: dict = {"device": device}
    if "nomic" in model_name.lower():
        model_kwargs["trust_remote_code"] = True
    return HuggingFaceEmbeddings(
        model_name=model_name,
        model_kwargs=model_kwargs,
        encode_kwargs={"normalize_embeddings": True},
    )


def get_embeddings(settings: Settings | None = None) -> Embeddings:
    settings = settings or get_settings()
    return get_embeddings_cached(settings.local_embedding_model, settings.embedding_device)


def embedding_dimension(embeddings: Embeddings, model_name: str) -> int:
    if model_name in KNOWN_EMBEDDING_DIMS:
        return KNOWN_EMBEDDING_DIMS[model_name]
    return len(embeddings.embed_query("dimension_probe"))
