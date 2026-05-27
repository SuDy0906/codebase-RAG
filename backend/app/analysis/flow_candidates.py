from __future__ import annotations

from collections import deque

from app.analysis.entrypoints import EntryPoint
from app.analysis.flow_models import Flow, FlowArtifact, FlowEdge, FlowStep, FlowTrigger, slugify_flow_id
from app.analysis.graph_models import CodeGraph, GraphEdge
from app.analysis.inventory import RepoInventory, category_for_path


def build_flow_candidates(
    inventory: RepoInventory,
    entrypoints: list[EntryPoint],
    graph: CodeGraph,
) -> list[Flow]:
    candidates: list[Flow] = []
    candidates.extend(build_api_flows(inventory, entrypoints, graph))
    candidates.extend(build_ui_flows(inventory, entrypoints, graph))
    candidates.extend(build_extension_flows(inventory, entrypoints, graph))
    candidates.extend(build_ingest_flows(inventory, entrypoints, graph))
    candidates.extend(build_rag_flows(inventory, entrypoints, graph))
    candidates.extend(build_auth_flows(inventory, entrypoints, graph))
    candidates.extend(build_data_flows(inventory, entrypoints, graph))
    return _dedupe_flows(candidates)


def build_api_flows(inventory: RepoInventory, entrypoints: list[EntryPoint], graph: CodeGraph) -> list[Flow]:
    flows: list[Flow] = []
    for entry in entrypoints:
        if entry.kind != "api_route":
            continue
        path = _walk(entry.file_path, graph, categories={"rag", "ingest", "data", "code"}, max_steps=7)
        flows.append(_flow_from_path(
            inventory,
            graph,
            path,
            name=f"{entry.method or 'API'} {entry.route or entry.file_path}",
            summary=f"Request enters {entry.file_path} and follows supported calls/imports.",
            category=_category_from_route(entry),
            trigger=entry,
        ))
    return flows


def build_ui_flows(inventory: RepoInventory, entrypoints: list[EntryPoint], graph: CodeGraph) -> list[Flow]:
    flows: list[Flow] = []
    for entry in entrypoints:
        if entry.kind not in {"page", "layout"}:
            continue
        path = _walk(entry.file_path, graph, categories={"ui", "api", "rag", "data"}, max_steps=6)
        flows.append(_flow_from_path(
            inventory,
            graph,
            path,
            name=f"UI {entry.route or entry.file_path}",
            summary=f"Page/component flow starting from {entry.file_path}.",
            category="ui",
            trigger=entry,
        ))
    return flows


def build_extension_flows(inventory: RepoInventory, entrypoints: list[EntryPoint], graph: CodeGraph) -> list[Flow]:
    files = [f for f, inv in inventory.files.items() if inv.category == "extension"]
    if len(files) < 2:
        return []
    start = next((e for e in entrypoints if e.kind.startswith("extension")), None)
    ordered = sorted(files, key=lambda p: (not p.endswith("manifest.json"), p))
    return [_flow_from_path(
        inventory,
        graph,
        ordered[:8],
        name="Browser extension startup",
        summary="Manifest and extension scripts wired by extension configuration.",
        category="extension",
        trigger=start,
    )]


def build_ingest_flows(inventory: RepoInventory, entrypoints: list[EntryPoint], graph: CodeGraph) -> list[Flow]:
    starts = [e for e in entrypoints if "ingest" in (e.route or "").lower() or "ingest" in e.file_path.lower()]
    starts.extend(EntryPoint(kind="script", file_path=f, trigger_label="ingest file") for f, inv in inventory.files.items() if inv.category == "ingest")
    return [_keyword_flow(inventory, graph, start, "ingest", "Repository ingest and indexing") for start in starts[:5]]


def build_rag_flows(inventory: RepoInventory, entrypoints: list[EntryPoint], graph: CodeGraph) -> list[Flow]:
    starts = [e for e in entrypoints if any(k in (e.route or "").lower() + e.file_path.lower() for k in ("chat", "rag", "ask"))]
    starts.extend(EntryPoint(kind="script", file_path=f, trigger_label="rag file") for f, inv in inventory.files.items() if inv.category == "rag")
    return [_keyword_flow(inventory, graph, start, "rag", "RAG answer generation") for start in starts[:5]]


def build_auth_flows(inventory: RepoInventory, entrypoints: list[EntryPoint], graph: CodeGraph) -> list[Flow]:
    starts = [e for e in entrypoints if e.kind == "middleware" or "auth" in e.file_path.lower()]
    starts.extend(EntryPoint(kind="script", file_path=f, trigger_label="auth file") for f, inv in inventory.files.items() if inv.category == "auth")
    return [_keyword_flow(inventory, graph, start, "auth", "Authentication and authorization") for start in starts[:5]]


def build_data_flows(inventory: RepoInventory, entrypoints: list[EntryPoint], graph: CodeGraph) -> list[Flow]:
    flows: list[Flow] = []
    for file_path, inv in inventory.files.items():
        if inv.category != "data":
            continue
        outgoing = [e.target_file for e in graph.outgoing(file_path) if e.target_file != file_path]
        path = [file_path, *outgoing[:5]]
        if len(path) >= 2:
            flows.append(_flow_from_path(
                inventory,
                graph,
                path,
                name=f"Data access via {file_path.split('/')[-1]}",
                summary="Read/write path around repository persistence or vector/index stores.",
                category="data",
                trigger=EntryPoint(kind="data_access", file_path=file_path, trigger_label="data access"),
            ))
    return flows[:5]


def _keyword_flow(inventory: RepoInventory, graph: CodeGraph, start: EntryPoint, category: str, title: str) -> Flow:
    path = _walk(start.file_path, graph, categories={category, "data", "code", "api"}, max_steps=8)
    related = [f for f, inv in inventory.files.items() if inv.category == category and f not in path]
    for file_path in related[: 8 - len(path)]:
        path.append(file_path)
    return _flow_from_path(
        inventory,
        graph,
        path,
        name=f"{title}: {start.route or start.file_path.split('/')[-1]}",
        summary=f"{title} path starting at {start.file_path}.",
        category=category,
        trigger=start,
    )


def _walk(start: str, graph: CodeGraph, categories: set[str], max_steps: int) -> list[str]:
    path = [start]
    q: deque[str] = deque([start])
    seen = {start}
    while q and len(path) < max_steps:
        current = q.popleft()
        edges = sorted(
            graph.outgoing(current),
            key=lambda e: (-(e.confidence or 0), e.edge_type, e.target_file),
        )
        for edge in edges:
            if edge.target_file in seen or edge.target_file == current:
                continue
            if category_for_path(edge.target_file) not in categories and edge.edge_type not in {"call", "api_call", "import"}:
                continue
            seen.add(edge.target_file)
            path.append(edge.target_file)
            q.append(edge.target_file)
            if len(path) >= max_steps:
                break
    return path


def _flow_from_path(
    inventory: RepoInventory,
    graph: CodeGraph,
    path: list[str],
    name: str,
    summary: str,
    category: str,
    trigger: EntryPoint | None,
) -> Flow:
    unique_path = [p for i, p in enumerate(path) if p in inventory.files and p not in path[:i]]
    steps = [_step_for_file(inventory, file_path, i + 1, category) for i, file_path in enumerate(unique_path)]
    edges: list[FlowEdge] = []
    for prev, nxt in zip(steps, steps[1:]):
        evidence = sorted(
            graph.between(prev.file_path, nxt.file_path),
            key=lambda e: (_edge_priority(e.edge_type), -(e.confidence or 0)),
        )
        edges.append(_flow_edge(evidence[0], prev.order, nxt.order) if evidence else FlowEdge(
            source_order=prev.order,
            target_order=nxt.order,
            label="inferred",
            edge_type="inferred",
            confidence=0.25,
            source_file=prev.file_path,
            target_file=nxt.file_path,
            evidence=f"No direct static edge found between {prev.file_path} and {nxt.file_path}",
        ))
    flow = Flow(
        id=slugify_flow_id(name),
        name=name,
        summary=summary,
        steps=steps,
        category=category,
        confidence=0.5,
        entrypoints=[steps[0].file_path] if steps else [],
        edges=edges,
        evidence=[_flow_edge(e, 0, 0) for e in graph.edges if e.source_file in unique_path and e.target_file in unique_path],
        triggers=[FlowTrigger(
            trigger_type=trigger.kind,
            label=trigger.trigger_label or name,
            file_path=trigger.file_path,
            symbol_name=trigger.symbol_name,
            route=trigger.route,
            method=trigger.method,
            line=trigger.start_line,
        )] if trigger else [],
        artifacts=_artifacts_for_category(category, unique_path),
    )
    return flow


def _step_for_file(inventory: RepoInventory, file_path: str, order: int, category: str) -> FlowStep:
    inv = inventory.files[file_path]
    chunk = inv.chunks[0] if inv.chunks else None
    symbol = chunk.symbol_name if chunk else None
    return FlowStep(
        order=order,
        file_path=file_path,
        symbol_name=symbol,
        start_line=chunk.start_line if chunk else None,
        end_line=chunk.end_line if chunk else None,
        explanation=f"{file_path} participates in the {category} flow.",
        step_type=inv.category,
        code_snippet=(chunk.content[:1200] if chunk else ""),
        evidence_chunk_id=(chunk.id if chunk else None),
        explanation_short=f"{symbol or file_path.split('/')[-1]} handles a {category} step.",
        explanation_detailed=f"Static inventory selected this file because it is connected by route/import/call/data evidence in a {category} path.",
        why="Included because static analysis found it on the candidate control or data path.",
        inputs=["request/event/state"] if order == 1 else ["previous step output"],
        outputs=["response/render/data update"] if category in {"api", "ui", "rag"} else ["next step input"],
        confidence=0.65 if chunk else 0.3,
    )


def _flow_edge(edge: GraphEdge, source_order: int, target_order: int) -> FlowEdge:
    return FlowEdge(
        source_order=source_order,
        target_order=target_order,
        label=edge.edge_type.replace("_", " "),
        evidence=edge.evidence,
        edge_type=edge.edge_type,
        confidence=edge.confidence,
        source_file=edge.source_file,
        target_file=edge.target_file,
        source_symbol=edge.source_symbol,
        target_symbol=edge.target_symbol,
        start_line=edge.start_line,
        end_line=edge.end_line,
        snippet=edge.snippet,
    )


def _edge_priority(edge_type: str) -> int:
    return {
        "route": 0,
        "event": 1,
        "api_call": 2,
        "call": 3,
        "render": 4,
        "data_write": 5,
        "data_read": 6,
        "import": 7,
        "external_call": 8,
        "inferred": 9,
    }.get(edge_type, 10)


def _category_from_route(entry: EntryPoint) -> str:
    text = f"{entry.route or ''} {entry.file_path}".lower()
    if "chat" in text or "rag" in text:
        return "rag"
    if "ingest" in text or "index" in text:
        return "ingest"
    if "auth" in text or "login" in text:
        return "auth"
    return "api"


def _artifacts_for_category(category: str, files: list[str]) -> list[FlowArtifact]:
    artifact_type = {
        "rag": "SSE event",
        "ingest": "vector index",
        "ui": "UI render",
        "data": "file write",
        "api": "API response",
        "auth": "token/session",
        "extension": "extension event",
    }.get(category, "output")
    return [FlowArtifact(artifact_type=artifact_type, name=artifact_type, file_path=files[-1] if files else None)]


def _dedupe_flows(flows: list[Flow]) -> list[Flow]:
    seen: set[tuple[str, ...]] = set()
    out: list[Flow] = []
    for flow in flows:
        key = tuple(s.file_path for s in flow.steps)
        if len(key) < 2 or key in seen:
            continue
        seen.add(key)
        out.append(flow)
    return out[:20]
