from __future__ import annotations

from app.analysis.entrypoints import EntryPoint
from app.analysis.flow_models import Flow, FlowGap
from app.analysis.graph_models import CodeGraph
from app.analysis.inventory import RepoInventory


def verify_flows(
    flows: list[Flow],
    inventory: RepoInventory,
    graph: CodeGraph,
    entrypoints: list[EntryPoint],
) -> list[Flow]:
    known_files = set(inventory.files)
    entry_files = {e.file_path for e in entrypoints}
    verified: list[Flow] = []
    for flow in _merge_overlapping(flows):
        flow.gaps = []
        flow.steps = [s for s in flow.steps if s.file_path in known_files]
        if len(flow.steps) < 2:
            continue
        for i, step in enumerate(flow.steps, start=1):
            step.order = i
            if not step.code_snippet:
                step.gaps.append(FlowGap(gap_type="missing_snippet", message="No indexed chunk snippet found.", file_path=step.file_path))
            if not step.why:
                step.why = "Included because static analysis placed this file on the candidate path."

        step_orders = {s.order for s in flow.steps}
        flow.edges = [e for e in flow.edges if e.source_order in step_orders and e.target_order in step_orders]
        for edge in flow.edges:
            if not edge.evidence and edge.edge_type != "inferred":
                flow.gaps.append(FlowGap(gap_type="missing_edge_evidence", message="Edge has no evidence snippet.", severity="warning"))
            if edge.edge_type == "inferred":
                flow.gaps.append(FlowGap(
                    gap_type="inferred_edge",
                    message=f"Inferred transition from step {edge.source_order} to step {edge.target_order}; no direct static edge was found.",
                    severity="warning",
                ))

        if flow.steps[0].file_path not in entry_files and not flow.triggers:
            flow.gaps.append(FlowGap(
                gap_type="weak_entrypoint",
                message="First step is not a detected route, page, script, extension event, or data source.",
                file_path=flow.steps[0].file_path,
                severity="warning",
            ))

        evidence_backed_steps = sum(1 for s in flow.steps if s.code_snippet or graph.outgoing(s.file_path))
        if evidence_backed_steps < 2:
            continue
        flow.confidence = _score_flow(flow, entry_files)
        flow.mermaid = _mermaid(flow)
        verified.append(flow)
    verified.sort(key=lambda f: (-f.confidence, f.category, f.name))
    return verified[:20]


def _score_flow(flow: Flow, entry_files: set[str]) -> float:
    step_score = sum(1 for s in flow.steps if s.code_snippet) / max(len(flow.steps), 1)
    direct_edges = [e for e in flow.edges if e.edge_type != "inferred" and e.evidence]
    edge_score = len(direct_edges) / max(len(flow.steps) - 1, 1)
    entry_score = 1.0 if flow.steps and flow.steps[0].file_path in entry_files else 0.55 if flow.triggers else 0.25
    consistency = 1.0 if not any(g.severity == "error" for g in flow.gaps) else 0.4
    gap_penalty = min(0.25, len(flow.gaps) * 0.04)
    score = (0.4 * step_score) + (0.3 * edge_score) + (0.15 * entry_score) + (0.15 * consistency) - gap_penalty
    return max(0.05, min(0.99, round(score, 3)))


def _merge_overlapping(flows: list[Flow]) -> list[Flow]:
    out: list[Flow] = []
    for flow in flows:
        current_files = {s.file_path for s in flow.steps}
        merged = False
        for existing in out:
            existing_files = {s.file_path for s in existing.steps}
            overlap = len(current_files & existing_files)
            if overlap >= min(len(current_files), len(existing_files), 3):
                if len(flow.steps) > len(existing.steps) or flow.confidence > existing.confidence:
                    existing.steps = flow.steps
                    existing.edges = flow.edges
                    existing.summary = flow.summary
                    existing.triggers = flow.triggers or existing.triggers
                    existing.artifacts = flow.artifacts or existing.artifacts
                merged = True
                break
        if not merged:
            out.append(flow)
    return out


def _mermaid(flow: Flow) -> str:
    lines = ["flowchart LR"]
    for step in flow.steps:
        label = f"{step.order}. {step.symbol_name or step.file_path.split('/')[-1]}"
        label = label.replace('"', "'")[:72]
        lines.append(f'  Step{step.order}["{label}"]')
    for edge in flow.edges:
        label = (edge.label or edge.edge_type or "next").replace('"', "'")[:32]
        style = "-.->" if edge.edge_type == "inferred" else "-->"
        lines.append(f'  Step{edge.source_order} {style}|"{label}"| Step{edge.target_order}')
    return "\n".join(lines)
