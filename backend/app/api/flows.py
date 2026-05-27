from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from fastapi import APIRouter, HTTPException

from app.analysis.flow_discovery import discover_flows
from app.analysis.flow_store import load_flows
from app.config import get_settings
from app.retrieval.faiss_store import index_is_ready, load_metadata, repair_metadata_from_bm25
from app.utils.sse import format_sse, sse_response

router = APIRouter(tags=["flows"])


def _flow_summary(flow):
    return {
        "id": flow.id,
        "name": flow.name,
        "summary": flow.summary,
        "category": flow.category,
        "confidence": flow.confidence,
        "entrypoints": flow.entrypoints,
        "steps": [],
        "edges": [],
        "gaps": [g.model_dump() for g in flow.gaps],
        "step_count": len(flow.steps),
        "gap_count": len(flow.gaps),
        "trigger": flow.triggers[0].model_dump() if flow.triggers else None,
    }


@router.get("/index/{repo_id}/flows")
def get_flows(repo_id: str):
    settings = get_settings()
    if not index_is_ready(repo_id, settings):
        raise HTTPException(status_code=404, detail="Index not found")
    repair_metadata_from_bm25(repo_id, settings)
    cached = load_flows(repo_id, settings)
    if not cached:
        return {
            "repo_id": repo_id,
            "analyzed": False,
            "generated_at": None,
            "flows": [],
        }
    return {
        "repo_id": repo_id,
        "analyzed": True,
        "generated_at": cached.generated_at,
        "flows": [_flow_summary(f) for f in cached.flows],
    }


@router.get("/index/{repo_id}/flows/{flow_id}")
def get_flow_detail(repo_id: str, flow_id: str):
    settings = get_settings()
    if not index_is_ready(repo_id, settings):
        raise HTTPException(status_code=404, detail="Index not found")
    cached = load_flows(repo_id, settings)
    if not cached:
        raise HTTPException(status_code=404, detail="Flows have not been analyzed")
    for flow in cached.flows:
        if flow.id == flow_id:
            return {"repo_id": repo_id, "flow": flow.model_dump()}
    raise HTTPException(status_code=404, detail="Flow not found")


@router.get("/index/{repo_id}/flows/{flow_id}/chart")
def get_flow_chart(repo_id: str, flow_id: str):
    settings = get_settings()
    if not index_is_ready(repo_id, settings):
        raise HTTPException(status_code=404, detail="Index not found")
    cached = load_flows(repo_id, settings)
    if not cached:
        raise HTTPException(status_code=404, detail="Flows have not been analyzed")
    for flow in cached.flows:
        if flow.id != flow_id:
            continue
        nodes = [
            {
                "id": f"step-{s.order}",
                "order": s.order,
                "label": s.symbol_name or s.file_path.split("/")[-1],
                "file_path": s.file_path,
                "start_line": s.start_line,
                "end_line": s.end_line,
                "step_type": s.step_type,
                "code_snippet": s.code_snippet,
                "explanation": s.explanation_detailed or s.explanation,
                "why": s.why,
                "inputs": s.inputs,
                "outputs": s.outputs,
                "confidence": s.confidence,
                "gaps": [g.model_dump() for g in s.gaps],
            }
            for s in flow.steps
        ]
        edges = [
            {
                "source": f"step-{e.source_order}",
                "target": f"step-{e.target_order}",
                "label": e.label,
                "edge_type": e.edge_type,
                "confidence": e.confidence,
                "evidence": e.evidence,
                "snippet": e.snippet,
                "source_file": e.source_file,
                "target_file": e.target_file,
            }
            for e in flow.edges
        ]
        return {
            "repo_id": repo_id,
            "flow_id": flow.id,
            "mermaid": flow.mermaid,
            "nodes": nodes,
            "edges": edges,
        }
    raise HTTPException(status_code=404, detail="Flow not found")


@router.get("/index/{repo_id}/flows/{flow_id}/evidence")
def get_flow_evidence(repo_id: str, flow_id: str):
    settings = get_settings()
    if not index_is_ready(repo_id, settings):
        raise HTTPException(status_code=404, detail="Index not found")
    cached = load_flows(repo_id, settings)
    if not cached:
        raise HTTPException(status_code=404, detail="Flows have not been analyzed")
    for flow in cached.flows:
        if flow.id == flow_id:
            return {
                "repo_id": repo_id,
                "flow_id": flow.id,
                "triggers": [t.model_dump() for t in flow.triggers],
                "artifacts": [a.model_dump() for a in flow.artifacts],
                "gaps": [g.model_dump() for g in flow.gaps],
                "edges": [e.model_dump() for e in flow.edges],
                "evidence": [e.model_dump() for e in flow.evidence],
            }
    raise HTTPException(status_code=404, detail="Flow not found")


async def _analyze_events(repo_id: str) -> AsyncIterator[str]:
    settings = get_settings()
    try:
        yield format_sse({"phase": "loading", "message": "Loading index...", "progress": 0.1})
        if not index_is_ready(repo_id, settings):
            raise ValueError("Index not found")
        repair_metadata_from_bm25(repo_id, settings)

        yield format_sse({"phase": "inventory", "message": "Building static inventory and entrypoints...", "progress": 0.2})
        yield format_sse({"phase": "graphs", "message": "Building import, symbol, call, route, event, and data graphs...", "progress": 0.4})
        yield format_sse({"phase": "candidates", "message": "Generating deterministic candidate flows...", "progress": 0.6})
        yield format_sse({"phase": "verify", "message": "Refining, verifying, and scoring flows...", "progress": 0.8})

        index = await discover_flows(repo_id, settings)

        yield format_sse({
            "phase": "done",
            "message": f"Found {len(index.flows)} flows",
            "progress": 1.0,
            "repo_id": repo_id,
            "generated_at": index.generated_at,
            "flows": [f.model_dump() for f in index.flows],
        })
    except Exception as e:
        yield format_sse({"phase": "error", "message": str(e), "progress": 0.0})


@router.post("/index/{repo_id}/flows/analyze")
async def analyze_flows(repo_id: str):
    settings = get_settings()
    if not index_is_ready(repo_id, settings):
        raise HTTPException(status_code=404, detail="Index not found")
    repair_metadata_from_bm25(repo_id, settings)
    return sse_response(_analyze_events(repo_id))
