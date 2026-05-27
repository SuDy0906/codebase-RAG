from __future__ import annotations

from app.analysis.flow_models import (
    FlowEdge,
    MAX_FLOWS,
    MAX_STEPS_PER_FLOW,
    Flow,
    FlowStep,
    slugify_flow_id,
)
from app.analysis.import_graph import ImportGraph, reorder_steps_by_imports


def _normalize_path(path: str) -> str:
    return path.replace("\\", "/").lstrip("./")


def validate_and_normalize_flows(
    raw_flows: list[dict],
    known_files: set[str],
    import_graph: ImportGraph | None = None,
) -> list[Flow]:
    known_norm = {_normalize_path(f) for f in known_files}
    flows: list[Flow] = []

    for raw in raw_flows[:MAX_FLOWS]:
        name = str(raw.get("name") or "Unnamed flow").strip()
        flow_id = slugify_flow_id(str(raw.get("id") or name))
        summary = str(raw.get("summary") or "").strip()
        steps_raw = raw.get("steps") or []
        if not isinstance(steps_raw, list):
            continue

        valid_steps: list[tuple[str, dict]] = []
        seen_files: set[str] = set()
        for step in steps_raw[:MAX_STEPS_PER_FLOW]:
            if not isinstance(step, dict):
                continue
            fp = _normalize_path(str(step.get("file_path") or ""))
            if not fp or fp not in known_norm or fp in seen_files:
                continue
            seen_files.add(fp)
            valid_steps.append((fp, step))

        if len(valid_steps) < 2:
            continue

        file_order = [fp for fp, _ in valid_steps]
        if import_graph:
            file_order = reorder_steps_by_imports(file_order, import_graph)

        steps: list[FlowStep] = []
        step_by_file = {fp: s for fp, s in valid_steps}
        for i, fp in enumerate(file_order, start=1):
            step = step_by_file[fp]
            steps.append(
                FlowStep(
                    order=i,
                    file_path=fp,
                    symbol_name=step.get("symbol_name"),
                    start_line=step.get("start_line"),
                    end_line=step.get("end_line"),
                    explanation=str(step.get("explanation") or "").strip(),
                    step_type=str(step.get("step_type") or "unknown").strip() or "unknown",
                    explanation_short=str(
                        step.get("explanation_short") or step.get("explanation") or ""
                    ).strip(),
                    explanation_detailed=str(
                        step.get("explanation_detailed") or step.get("explanation") or ""
                    ).strip(),
                )
            )

        flows.append(
            Flow(
                id=flow_id,
                name=name,
                summary=summary,
                steps=steps,
                category=str(raw.get("category") or "unknown").strip() or "unknown",
                confidence=float(raw.get("confidence") or 0.5),
            )
        )

    return flows


def enrich_flow_with_edges(flow: Flow, import_graph: ImportGraph | None = None) -> Flow:
    """Attach default sequential edges and Mermaid chart text."""
    edges: list[FlowEdge] = []
    for idx, step in enumerate(flow.steps[:-1]):
        nxt = flow.steps[idx + 1]
        supported = bool(import_graph and nxt.file_path in import_graph.get(step.file_path, set()))
        step.imports_next = supported
        edges.append(
            FlowEdge(
                source_order=step.order,
                target_order=nxt.order,
                label="imports" if supported else "next",
                evidence=f"{step.file_path} -> {nxt.file_path}",
            )
        )
    flow.edges = edges
    lines = ["flowchart LR"]
    for step in flow.steps:
        label = f"{step.order}. {step.symbol_name or step.file_path.split('/')[-1]}"
        lines.append(f'  Step{step.order}["{label[:60]}"]')
    for edge in edges:
        label = edge.label or "next"
        lines.append(f'  Step{edge.source_order} -->|"{label}"| Step{edge.target_order}')
    flow.mermaid = "\n".join(lines)
    if flow.steps and not flow.entrypoints:
        flow.entrypoints = [flow.steps[0].file_path]
    return flow
