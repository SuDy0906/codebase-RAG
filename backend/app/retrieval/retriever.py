from __future__ import annotations

from dataclasses import dataclass

from langchain_core.documents import Document

from app.config import Settings, get_settings
from app.models import CodeChunk
from app.retrieval import bm25_store, hybrid_retriever
from app.retrieval.embeddings import format_query
from app.retrieval.faiss_store import load_index
from app.retrieval.file_hints import extract_file_hints, file_path_matches_hint
from app.retrieval.reranker import rerank_documents


@dataclass
class ScoredDocument:
    document: Document
    score: float
    retrieval_rank: int


def _chunk_to_document(c: CodeChunk) -> Document:
    return Document(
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


def _matches_any_hint(file_path: str, hints: list[str]) -> bool:
    return any(file_path_matches_hint(file_path, h) for h in hints)


def _expand_file_chunks(
    hints: list[str],
    chunk_map: dict[str, CodeChunk],
    existing_ids: set[str],
    settings: Settings,
) -> list[Document]:
    matched_files: set[str] = set()
    for hint in hints:
        for c in chunk_map.values():
            if file_path_matches_hint(c.file_path, hint):
                matched_files.add(c.file_path)
    if len(matched_files) != 1:
        return []

    target = next(iter(matched_files))
    extra: list[Document] = []
    budget = settings.file_expand_max_chunks
    for c in chunk_map.values():
        if c.file_path != target or c.id in existing_ids:
            continue
        extra.append(_chunk_to_document(c))
        if len(extra) >= budget:
            break
    return extra


def _expand_all_hint_files(
    hints: list[str],
    chunk_map: dict[str, CodeChunk],
    existing_ids: set[str],
    settings: Settings,
) -> list[Document]:
    matched_files: set[str] = set()
    for hint in hints:
        for c in chunk_map.values():
            if file_path_matches_hint(c.file_path, hint):
                matched_files.add(c.file_path)

    extra: list[Document] = []
    per_file = max(1, settings.file_expand_max_chunks // max(len(matched_files), 1))
    for target in matched_files:
        count = 0
        for c in chunk_map.values():
            if c.file_path != target or c.id in existing_ids:
                continue
            extra.append(_chunk_to_document(c))
            count += 1
            if count >= per_file:
                break
    return extra


def _apply_file_boost(
    docs_by_id: dict[str, tuple[Document, float]],
    hints: list[str],
    chunk_map: dict[str, CodeChunk],
    settings: Settings,
) -> dict[str, tuple[Document, float]]:
    if not hints:
        return docs_by_id

    for cid, c in chunk_map.items():
        if cid in docs_by_id:
            continue
        if _matches_any_hint(c.file_path, hints):
            docs_by_id[cid] = (_chunk_to_document(c), 0.95)

    for cid, (doc, score) in list(docs_by_id.items()):
        fp = doc.metadata.get("file_path", "")
        if _matches_any_hint(fp, hints):
            docs_by_id[cid] = (doc, max(score, 0.9))

    return docs_by_id


def _restrict_to_focus(
    docs_by_id: dict[str, tuple[Document, float]],
    focus_files: list[str],
    chunk_map: dict[str, CodeChunk],
) -> dict[str, tuple[Document, float]]:
    if not focus_files:
        return docs_by_id

    restricted: dict[str, tuple[Document, float]] = {}
    for cid, (doc, score) in docs_by_id.items():
        fp = doc.metadata.get("file_path", "")
        if _matches_any_hint(fp, focus_files):
            restricted[cid] = (doc, score)

    if restricted:
        return restricted

    for cid, c in chunk_map.items():
        if _matches_any_hint(c.file_path, focus_files):
            restricted[cid] = (_chunk_to_document(c), 0.92)
    return restricted


async def retrieve_scored_documents(
    repo_id: str,
    question: str,
    settings: Settings | None = None,
    focus_files: list[str] | None = None,
    expand_context: bool = False,
) -> list[ScoredDocument]:
    settings = settings or get_settings()
    store = load_index(repo_id, settings)
    formatted_query = format_query(question, settings.local_embedding_model)
    hints = extract_file_hints(question)
    if focus_files:
        hints = list(dict.fromkeys([*focus_files, *hints]))

    candidate_k = max(settings.retrieval_k_dense, settings.retrieval_k_sparse, 20)

    if settings.retrieval_mode == "dense":
        hits = store.similarity_search_with_score(formatted_query, k=candidate_k)
        hits = hybrid_retriever.filter_by_min_score(hits, settings.retrieval_min_score)
        docs = [d for d, _ in hits]
        if focus_files:
            docs = [d for d in docs if _matches_any_hint(d.metadata.get("file_path", ""), focus_files)]
        ranked = rerank_documents(question, docs, settings.retrieval_k, settings)
        return [
            ScoredDocument(document=d, score=s, retrieval_rank=i + 1)
            for i, (d, s) in enumerate(ranked)
        ]

    dense_hits = hybrid_retriever.dense_search_with_score(
        repo_id, question, settings.retrieval_k_dense, settings
    )
    dense_hits = hybrid_retriever.filter_by_min_score(
        dense_hits, settings.retrieval_min_score
    )
    dense_ids = [d.metadata["chunk_id"] for d, _ in dense_hits]
    dense_scores = {
        d.metadata["chunk_id"]: hybrid_retriever.distance_to_similarity(dist)
        for d, dist in dense_hits
    }

    bm25_data = await bm25_store.load_bm25_async(repo_id, settings)
    sparse_ids: list[str] = []
    if bm25_data:
        bm25: bm25_store.BM25Okapi = bm25_data["bm25"]
        ids: list[str] = bm25_data["ids"]
        scores = bm25.get_scores(question.lower().split())
        ranked_sparse = sorted(zip(ids, scores), key=lambda x: -x[1])[: settings.retrieval_k_sparse]
        sparse_ids = [i for i, s in ranked_sparse if s > 0]

    fused_ids = hybrid_retriever.rrf_fuse(
        [dense_ids, sparse_ids], top_n=candidate_k
    )
    chunk_map: dict[str, CodeChunk] = bm25_data.get("chunks", {}) if bm25_data else {}

    docs_by_id: dict[str, tuple[Document, float]] = {}
    for cid in fused_ids:
        score = dense_scores.get(cid, 0.5)
        if cid in chunk_map:
            docs_by_id[cid] = (_chunk_to_document(chunk_map[cid]), score)
        else:
            for d, dist in dense_hits:
                if d.metadata.get("chunk_id") == cid:
                    docs_by_id[cid] = (d, hybrid_retriever.distance_to_similarity(dist))
                    break

    docs_by_id = _apply_file_boost(docs_by_id, hints, chunk_map, settings)
    if focus_files:
        docs_by_id = _restrict_to_focus(docs_by_id, focus_files, chunk_map)

    existing_ids = set(docs_by_id.keys())
    if expand_context:
        for extra in _expand_all_hint_files(hints, chunk_map, existing_ids, settings):
            cid = extra.metadata["chunk_id"]
            if cid not in docs_by_id:
                docs_by_id[cid] = (extra, 0.88)
                existing_ids.add(cid)
    else:
        for extra in _expand_file_chunks(hints, chunk_map, existing_ids, settings):
            cid = extra.metadata["chunk_id"]
            if cid not in docs_by_id:
                docs_by_id[cid] = (extra, 0.85)

    ordered = sorted(docs_by_id.values(), key=lambda x: -x[1])[:candidate_k]
    docs = [d for d, _ in ordered]
    if not docs:
        return []

    ranked = rerank_documents(question, docs, settings.retrieval_k, settings)
    if settings.retrieval_min_score > 0:
        ranked = [(d, s) for d, s in ranked if s >= settings.retrieval_min_score]
    if focus_files:
        ranked = [
            (d, s)
            for d, s in ranked
            if _matches_any_hint(d.metadata.get("file_path", ""), focus_files)
        ]

    return [
        ScoredDocument(document=d, score=s, retrieval_rank=i + 1)
        for i, (d, s) in enumerate(ranked[: settings.retrieval_k])
    ]


async def retrieve_documents(
    repo_id: str,
    question: str,
    settings: Settings | None = None,
    **kwargs,
) -> list[Document]:
    scored = await retrieve_scored_documents(repo_id, question, settings, **kwargs)
    return [s.document for s in scored]
