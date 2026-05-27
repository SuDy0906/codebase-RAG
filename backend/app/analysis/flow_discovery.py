from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from app.analysis.entrypoints import extract_entrypoints
from app.analysis.flow_candidates import build_flow_candidates
from app.analysis.flow_models import FlowIndex
from app.analysis.flow_refiner import refine_candidates_with_llm
from app.analysis.flow_store import save_flows
from app.analysis.flow_verifier import verify_flows
from app.analysis.frameworks import detect_frameworks
from app.analysis.import_graph import build_import_graph
from app.analysis.inventory import build_inventory
from app.analysis.reference_graph import build_code_graph
from app.config import Settings, get_settings
from app.ingestion.repo_loader import get_repo_root


async def discover_flows(repo_id: str, settings: Settings | None = None) -> FlowIndex:
    settings = settings or get_settings()
    repo_root = get_repo_root(repo_id, settings)

    inventory = await build_inventory(repo_id, repo_root, settings)
    if not inventory.files:
        return FlowIndex.empty(repo_id)

    profile = detect_frameworks(inventory)
    entrypoints = extract_entrypoints(inventory, profile)
    import_graph = await asyncio.to_thread(build_import_graph, repo_root, settings)
    code_graph = await asyncio.to_thread(build_code_graph, inventory, import_graph, entrypoints)
    candidates = build_flow_candidates(inventory, entrypoints, code_graph)
    refined = await refine_candidates_with_llm(candidates, settings)
    flows = verify_flows(refined, inventory, code_graph, entrypoints)

    index = FlowIndex(
        repo_id=repo_id,
        generated_at=datetime.now(timezone.utc).isoformat(),
        flows=flows,
        candidates=candidates,
    )
    save_flows(index, settings)
    return index
