from __future__ import annotations

from collections.abc import AsyncIterator

from langchain_groq import ChatGroq
from langchain_core.messages import AIMessageChunk, HumanMessage, SystemMessage

from app.agent.graders import citation_check, grade_evidence
from app.agent.models import AgentState, ToolCallRecord, ToolSource
from app.agent import tools
from app.config import Settings, get_settings
from app.generation.prompts import format_docs
from app.utils.token_cost import (
    ChatTurnUsage,
    build_chat_turn_usage,
    count_tokens,
    estimate_chat_cost,
)


def _dedupe_sources(sources: list[ToolSource]) -> list[ToolSource]:
    seen: set[tuple[str, int, int, str | None]] = set()
    out: list[ToolSource] = []
    for s in sources:
        key = (s.file_path, s.start_line, s.end_line, s.symbol_name)
        if key in seen:
            continue
        seen.add(key)
        s.id = len(out) + 1
        out.append(s)
    return out


def _sources_as_context(sources: list[ToolSource]) -> str:
    blocks = []
    for s in sources:
        blocks.append(
            f"Context [{s.id}]: File: {s.file_path} "
            f"(Lines {s.start_line}-{s.end_line})\n"
            f"Symbol: {s.symbol_name or 'n/a'}\n"
            f"{s.content}"
        )
    return "\n\n---\n\n".join(blocks)


def _tool_summary(sources: list[ToolSource]) -> str:
    if not sources:
        return "0 sources"
    files = list(dict.fromkeys(s.file_path for s in sources[:5]))
    return f"{len(sources)} sources: {', '.join(files)}"


async def _run_search(
    state: AgentState,
    settings: Settings,
    query: str,
    *,
    focus_files: list[str] | None = None,
) -> list[ToolSource]:
    sources = await tools.search_codebase(
        state.repo_id,
        query,
        settings,
        focus_files=focus_files,
        k=settings.retrieval_k,
        start_id=len(state.sources) + 1,
    )
    state.sources.extend(sources)
    state.tool_calls.append(
        ToolCallRecord(
            "search_codebase",
            {"query": query, "focus_files": focus_files or []},
            len(sources),
            _tool_summary(sources),
        )
    )
    return sources


async def _read_top_snippets(
    state: AgentState,
    settings: Settings,
    *,
    limit: int = 3,
) -> list[ToolSource]:
    additions: list[ToolSource] = []
    for src in state.sources[:limit]:
        snippet = tools.read_snippet(
            state.repo_id,
            src.file_path,
            src.start_line,
            src.end_line,
            settings,
            source_id=len(state.sources) + len(additions) + 1,
        )
        snippet.symbol_name = src.symbol_name
        snippet.evidence_chunk_id = src.evidence_chunk_id
        additions.append(snippet)
    state.sources.extend(additions)
    state.tool_calls.append(
        ToolCallRecord(
            "read_snippet",
            {"top_sources": limit},
            len(additions),
            _tool_summary(additions),
        )
    )
    return additions


async def stream_agent_answer(
    repo_id: str,
    question: str,
    settings: Settings | None = None,
    *,
    focus_files: list[str] | None = None,
    history: list[dict] | None = None,
    max_steps: int | None = None,
    tool_debug: bool = False,
    flow_id: str | None = None,
) -> AsyncIterator[dict]:
    settings = settings or get_settings()
    max_steps = max(1, min(max_steps or settings.agent_max_steps, settings.agent_max_steps))
    state = AgentState(repo_id=repo_id, question=question, history=history or [])

    yield {"type": "phase", "phase": "planning"}
    state.plan = [
        "Search codebase for relevant chunks",
        "Read exact snippets for top evidence",
        "Grade evidence and retry if needed",
        "Generate cited answer",
        "Check citations",
    ]
    if tool_debug:
        yield {"type": "agent_trace", "trace": {"plan": state.plan}}

    yield {"type": "tool_start", "tool": "search_codebase", "input": {"query": question}}
    first = await _run_search(state, settings, question, focus_files=focus_files)
    yield {"type": "tool_result", "tool": "search_codebase", "count": len(first), "summary": _tool_summary(first)}

    if flow_id:
        yield {"type": "tool_start", "tool": "get_flow", "input": {"flow_id": flow_id}}
        flow = tools.get_flow(repo_id, flow_id, settings)
        if flow:
            state.observations.append(f"Selected flow: {flow.get('name')}\n{flow.get('summary')}")
        state.tool_calls.append(ToolCallRecord("get_flow", {"flow_id": flow_id}, 1 if flow else 0))
        yield {"type": "tool_result", "tool": "get_flow", "count": 1 if flow else 0}

    yield {"type": "tool_start", "tool": "read_snippet", "input": {"top_sources": 3}}
    snippets = await _read_top_snippets(state, settings, limit=3)
    yield {"type": "tool_result", "tool": "read_snippet", "count": len(snippets), "summary": _tool_summary(snippets)}

    state.sources = _dedupe_sources(state.sources)[: settings.agent_max_tool_results]
    grade = grade_evidence(question, state.sources)
    state.confidence = grade.confidence
    yield {"type": "phase", "phase": "grading", "grade": grade.to_dict()}

    steps_used = 2
    if not grade.is_sufficient and steps_used < max_steps:
        retry_query = grade.suggested_query or f"{question} implementation details"
        yield {"type": "tool_start", "tool": "search_codebase", "input": {"query": retry_query, "retry": True}}
        retry = await _run_search(
            state,
            settings,
            retry_query,
            focus_files=focus_files or grade.suggested_focus_files[:1] or None,
        )
        yield {"type": "tool_result", "tool": "search_codebase", "count": len(retry), "summary": _tool_summary(retry)}
        steps_used += 1
        state.sources = _dedupe_sources(state.sources)[: settings.agent_max_tool_results]
        grade = grade_evidence(question, state.sources)
        state.confidence = grade.confidence
        yield {"type": "phase", "phase": "grading", "grade": grade.to_dict()}

    public_sources = [s.to_public_dict() for s in state.sources[: settings.retrieval_k]]
    yield {"type": "sources", "sources": public_sources}

    if not state.sources:
        msg = "No relevant code evidence found; try re-indexing or focusing a file."
        yield {"type": "token", "content": msg}
        usage = build_chat_turn_usage(question, "", question, msg, settings)
        yield {"type": "usage", "usage": usage.to_dict()}
        yield {"type": "done"}
        return

    yield {"type": "phase", "phase": "generating"}
    context = _sources_as_context(state.sources[: settings.agent_max_tool_results])
    system = SystemMessage(content=(
        "You are an agentic codebase RAG assistant. Answer ONLY from the gathered tool evidence. "
        "Every factual claim about code must cite source ids like [1]. "
        "If evidence is insufficient, say what is not found in the provided code evidence."
    ))
    history_text = "\n".join(
        f"{m.get('role', 'user')}: {m.get('content', '')}" for m in (history or [])[-6:]
    )
    human = HumanMessage(content=(
        f"Question: {question}\n\n"
        f"Conversation history:\n{history_text or '(none)'}\n\n"
        f"Evidence confidence: {state.confidence:.2f}\n\n"
        f"Tool evidence:\n{context}"
    ))
    llm = ChatGroq(
        model=settings.groq_model,
        groq_api_key=settings.groq_api_key,
        streaming=True,
        temperature=settings.chat_temperature,
    )
    prompt_text = f"{system.content}\n{human.content}"
    answer_parts: list[str] = []
    completion_from_api: int | None = None

    async for chunk in llm.astream([system, human]):
        if isinstance(chunk, AIMessageChunk):
            meta = getattr(chunk, "usage_metadata", None) or getattr(chunk, "response_metadata", {})
            if isinstance(meta, dict):
                usage_meta = meta.get("usage") or meta.get("token_usage") or {}
                if usage_meta:
                    completion_from_api = usage_meta.get("completion_tokens") or usage_meta.get("output_tokens")
            if chunk.content:
                answer_parts.append(chunk.content if isinstance(chunk.content, str) else str(chunk.content))
                yield {"type": "token", "content": chunk.content}

    answer = "".join(answer_parts)
    state.answer = answer
    cite_grade = citation_check(answer, state.sources)
    yield {"type": "phase", "phase": "citation_check", "grade": cite_grade.to_dict()}
    if tool_debug:
        yield {"type": "agent_trace", "trace": {"tool_calls": [t.to_dict() for t in state.tool_calls]}}

    if completion_from_api is not None:
        prompt_tokens = count_tokens(prompt_text)
        usage = ChatTurnUsage(
            question_tokens=count_tokens(question),
            context_tokens=count_tokens(context),
            prompt_tokens=prompt_tokens,
            completion_tokens=int(completion_from_api),
            total_tokens=prompt_tokens + int(completion_from_api),
            estimated_usd=estimate_chat_cost(prompt_tokens, int(completion_from_api), settings),
        )
    else:
        usage = build_chat_turn_usage(question, context, prompt_text, answer, settings)

    yield {"type": "usage", "usage": usage.to_dict()}
    yield {"type": "done"}
