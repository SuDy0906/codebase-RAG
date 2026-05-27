from app.analysis.flow_models import Flow, FlowStep
from app.analysis.flow_validation import enrich_flow_with_edges


def test_enrich_flow_with_edges_adds_mermaid_and_edges():
    flow = Flow(
        id="chat",
        name="Chat",
        summary="Chat flow",
        steps=[
            FlowStep(order=1, file_path="app/api/chat.py", symbol_name="chat"),
            FlowStep(order=2, file_path="app/generation/chain.py", symbol_name="stream_answer"),
        ],
    )
    enriched = enrich_flow_with_edges(
        flow,
        {"app/api/chat.py": {"app/generation/chain.py"}, "app/generation/chain.py": set()},
    )
    assert enriched.edges
    assert enriched.edges[0].label == "imports"
    assert "flowchart LR" in enriched.mermaid
    assert "Step1" in enriched.mermaid


def test_flow_step_v2_fields_are_optional():
    step = FlowStep(order=1, file_path="x.py")
    assert step.step_type == "unknown"
    assert step.code_snippet == ""
