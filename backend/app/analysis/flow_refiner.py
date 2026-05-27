from __future__ import annotations

import json
import re

from app.analysis.flow_models import Flow
from app.config import Settings


REFINER_SYSTEM = """You refine candidate code flows. You are not the source of truth.
Return ONLY JSON:
{
  "name": "Short human title",
  "summary": "One sentence",
  "confidence_delta": 0.0,
  "steps": [
    {
      "order": 1,
      "explanation_short": "Brief role",
      "explanation_detailed": "Detailed evidence-backed explanation",
      "why": "Why this step matters",
      "inputs": ["input names"],
      "outputs": ["output names"]
    }
  ],
  "missing_evidence_notes": ["note"]
}

Rules:
- Do not add files, steps, symbols, or edges.
- Do not reorder steps unless graph evidence in the candidate already supports it.
- Mark uncertainty in missing_evidence_notes instead of filling gaps.
- Use only candidate snippets and graph evidence.
- If unsure, keep the candidate unchanged."""


async def refine_candidates_with_llm(candidates: list[Flow], settings: Settings) -> list[Flow]:
    if not settings.groq_api_key:
        return candidates
    try:
        from langchain_core.messages import HumanMessage, SystemMessage
        from langchain_groq import ChatGroq
    except ModuleNotFoundError:
        return candidates

    llm = ChatGroq(
        model=settings.groq_model,
        groq_api_key=settings.groq_api_key,
        temperature=0.05,
    )
    refined: list[Flow] = []
    for flow in candidates[:20]:
        try:
            payload = _bundle_for_llm(flow)
            response = await llm.ainvoke([
                SystemMessage(content=REFINER_SYSTEM),
                HumanMessage(content=json.dumps(payload, indent=2)[:12000]),
            ])
            content = response.content if isinstance(response.content, str) else str(response.content)
            refined.append(_apply_refinement(flow, _parse_json(content)))
        except Exception:
            refined.append(flow)
    return refined


def _bundle_for_llm(flow: Flow) -> dict:
    return {
        "id": flow.id,
        "name": flow.name,
        "category": flow.category,
        "summary": flow.summary,
        "triggers": [t.model_dump() for t in flow.triggers],
        "steps": [
            {
                "order": s.order,
                "file_path": s.file_path,
                "symbol_name": s.symbol_name,
                "start_line": s.start_line,
                "end_line": s.end_line,
                "snippet": s.code_snippet[:900],
                "current_explanation": s.explanation_detailed or s.explanation,
            }
            for s in flow.steps
        ],
        "edges": [e.model_dump() for e in flow.edges],
        "gaps": [g.model_dump() for g in flow.gaps],
    }


def _apply_refinement(flow: Flow, data: dict) -> Flow:
    flow.name = str(data.get("name") or flow.name).strip() or flow.name
    flow.summary = str(data.get("summary") or flow.summary).strip() or flow.summary
    delta = data.get("confidence_delta")
    if isinstance(delta, int | float):
        flow.confidence = max(0.05, min(0.99, flow.confidence + float(delta)))
    by_order = {s.order: s for s in flow.steps}
    for raw in data.get("steps") or []:
        if not isinstance(raw, dict):
            continue
        step = by_order.get(int(raw.get("order") or 0))
        if not step:
            continue
        step.explanation_short = str(raw.get("explanation_short") or step.explanation_short).strip()
        step.explanation_detailed = str(raw.get("explanation_detailed") or step.explanation_detailed).strip()
        step.explanation = step.explanation_short or step.explanation
        step.why = str(raw.get("why") or step.why).strip()
        if isinstance(raw.get("inputs"), list):
            step.inputs = [str(x) for x in raw["inputs"][:8]]
        if isinstance(raw.get("outputs"), list):
            step.outputs = [str(x) for x in raw["outputs"][:8]]
    return flow


def _parse_json(text: str) -> dict:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if fence:
        text = fence.group(1).strip()
    return json.loads(text)
