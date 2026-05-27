from __future__ import annotations

from collections.abc import AsyncIterator

from langchain_groq import ChatGroq
from langchain_core.messages import AIMessageChunk

from app.config import Settings, get_settings
from app.generation.prompts import build_chat_messages, format_docs
from app.retrieval.retriever import ScoredDocument, retrieve_scored_documents
from app.utils.token_cost import (
    ChatTurnUsage,
    build_chat_turn_usage,
    count_tokens,
    estimate_chat_cost,
)


def sources_from_scored(scored: list[ScoredDocument]) -> list[dict]:
    out = []
    for s in scored:
        doc = s.document
        preview = doc.page_content[:200].replace("\n", " ")
        out.append({
            "id": s.retrieval_rank,
            "file_path": doc.metadata.get("file_path"),
            "start_line": doc.metadata.get("start_line"),
            "end_line": doc.metadata.get("end_line"),
            "symbol_name": doc.metadata.get("symbol_name"),
            "preview": preview,
            "score": round(float(s.score), 4),
            "retrieval_rank": s.retrieval_rank,
        })
    return out


async def stream_answer(
    repo_id: str,
    question: str,
    settings: Settings | None = None,
    live_citations_first: bool = True,
    focus_files: list[str] | None = None,
    expand_context: bool = False,
    history: list[dict] | None = None,
) -> AsyncIterator[dict]:
    settings = settings or get_settings()
    yield {"type": "phase", "phase": "retrieving"}

    scored = await retrieve_scored_documents(
        repo_id,
        question,
        settings,
        focus_files=focus_files,
        expand_context=expand_context,
    )

    if not scored:
        msg = "No relevant code found; try rephrasing or re-indexing."
        yield {"type": "sources", "sources": []}
        yield {"type": "token", "content": msg}
        usage = build_chat_turn_usage(question, "", question, msg, settings)
        yield {"type": "usage", "usage": usage.to_dict()}
        yield {"type": "done"}
        return

    src = sources_from_scored(scored)
    if live_citations_first:
        yield {"type": "sources", "sources": src}

    yield {"type": "phase", "phase": "generating"}

    docs = [s.document for s in scored]
    context = format_docs(docs)
    llm = ChatGroq(
        model=settings.groq_model,
        groq_api_key=settings.groq_api_key,
        streaming=True,
        temperature=settings.chat_temperature,
    )
    messages = build_chat_messages(context, question, history)
    prompt_text = "\n".join(
        m.content if isinstance(m.content, str) else str(m.content) for m in messages
    )

    answer_parts: list[str] = []
    completion_from_api: int | None = None

    async for chunk in llm.astream(messages):
        if isinstance(chunk, AIMessageChunk):
            meta = getattr(chunk, "usage_metadata", None) or getattr(chunk, "response_metadata", {})
            if isinstance(meta, dict):
                usage_meta = meta.get("usage") or meta.get("token_usage") or {}
                if usage_meta:
                    completion_from_api = usage_meta.get("completion_tokens") or usage_meta.get(
                        "output_tokens"
                    )
            if chunk.content:
                answer_parts.append(
                    chunk.content if isinstance(chunk.content, str) else str(chunk.content)
                )
                yield {"type": "token", "content": chunk.content}

    answer = "".join(answer_parts)
    if completion_from_api is not None:
        completion_tokens = int(completion_from_api)
        prompt_tokens = count_tokens(prompt_text)
        usage = ChatTurnUsage(
            question_tokens=count_tokens(question),
            context_tokens=count_tokens(context),
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
            estimated_usd=estimate_chat_cost(prompt_tokens, completion_tokens, settings),
        )
    else:
        usage = build_chat_turn_usage(question, context, prompt_text, answer, settings)

    if not live_citations_first:
        yield {"type": "sources", "sources": src}
    yield {"type": "usage", "usage": usage.to_dict()}
    yield {"type": "done"}
