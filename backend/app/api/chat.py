from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import APIRouter, HTTPException

from app.api.schemas import ChatRequest
from app.agent.graph import stream_agent_answer
from app.config import get_settings
from app.generation.chain import stream_answer
from app.retrieval.faiss_store import index_is_ready, repair_metadata_from_bm25
from app.utils.sse import format_sse, sse_response

router = APIRouter(prefix="/chat", tags=["chat"])


async def _chat_events(body: ChatRequest) -> AsyncIterator[str]:
    settings = get_settings()
    if not index_is_ready(body.repo_id, settings):
        yield format_sse({"type": "error", "message": f"No index for repo_id={body.repo_id}"})
        return
    repair_metadata_from_bm25(body.repo_id, settings)
    history = [{"role": m.role, "content": m.content} for m in body.history]
    try:
        stream = (
            stream_agent_answer(
                body.repo_id,
                body.question,
                settings,
                focus_files=body.focus_files or None,
                history=history or None,
                max_steps=body.max_steps,
                tool_debug=body.tool_debug,
                flow_id=body.flow_id,
            )
            if body.mode == "agentic"
            else stream_answer(
                body.repo_id,
                body.question,
                settings,
                live_citations_first=True,
                focus_files=body.focus_files or None,
                expand_context=body.expand_context,
                history=history or None,
            )
        )
        async for event in stream:
            yield format_sse(event)
    except Exception as e:
        yield format_sse({"type": "error", "message": str(e)})


@router.post("")
async def chat(body: ChatRequest):
    if not body.question.strip():
        raise HTTPException(status_code=400, detail="question is required")
    return sse_response(_chat_events(body))
