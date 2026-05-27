from pathlib import Path

from app.analysis.entrypoints import extract_entrypoints
from app.analysis.flow_candidates import build_flow_candidates
from app.analysis.flow_models import Flow, FlowStep
from app.analysis.flow_verifier import verify_flows
from app.analysis.frameworks import detect_frameworks
from app.analysis.inventory import FileInventory, RepoInventory, category_for_path
from app.analysis.reference_graph import build_code_graph
from app.models import CodeChunk


def _chunk(file_path: str, symbol: str, content: str, start: int = 1) -> CodeChunk:
    return CodeChunk(
        id=CodeChunk.stable_id(file_path, "function", symbol),
        content=content,
        file_path=file_path,
        start_line=start,
        end_line=start + len(content.splitlines()) - 1,
        node_type="function",
        symbol_name=symbol,
        language="python",
    )


def _inventory() -> RepoInventory:
    chunks = [
        _chunk(
            "app/api/chat.py",
            "chat",
            'from app.generation.chain import stream_answer\n\n@router.post("/chat")\nasync def chat():\n    return await stream_answer()',
        ),
        _chunk("app/generation/chain.py", "stream_answer", "def stream_answer():\n    return retrieve_scored_documents()"),
        _chunk("app/retrieval/retriever.py", "retrieve_scored_documents", "def retrieve_scored_documents():\n    return []"),
    ]
    files = {
        c.file_path: FileInventory(c.file_path, c.language, category_for_path(c.file_path), [c])
        for c in chunks
    }
    return RepoInventory(repo_id="test", repo_root=Path("."), files=files)


def test_v3_extracts_entrypoint_graph_candidate_and_mermaid():
    inventory = _inventory()
    profile = detect_frameworks(inventory)
    entrypoints = extract_entrypoints(inventory, profile)
    assert any(e.kind == "api_route" and e.route == "/chat" for e in entrypoints)

    import_graph = {
        "app/api/chat.py": {"app/generation/chain.py"},
        "app/generation/chain.py": {"app/retrieval/retriever.py"},
        "app/retrieval/retriever.py": set(),
    }
    graph = build_code_graph(inventory, import_graph, entrypoints)
    assert any(e.edge_type == "call" and e.target_file == "app/generation/chain.py" for e in graph.edges)

    candidates = build_flow_candidates(inventory, entrypoints, graph)
    verified = verify_flows(candidates, inventory, graph, entrypoints)
    chat_flow = next(f for f in verified if f.category == "rag")

    assert [s.file_path for s in chat_flow.steps][:2] == [
        "app/api/chat.py",
        "app/generation/chain.py",
    ]
    assert all(s.code_snippet for s in chat_flow.steps)
    assert "call" in {e.edge_type for e in chat_flow.edges}
    assert "flowchart LR" in chat_flow.mermaid
    assert "|\"call\"|" in chat_flow.mermaid or "|\"import\"|" in chat_flow.mermaid


def test_v3_verifier_rejects_hallucinated_files():
    inventory = _inventory()
    graph = build_code_graph(inventory, {}, [])
    fake = Flow(
        id="fake",
        name="Fake",
        summary="Bad flow",
        steps=[
            FlowStep(order=1, file_path="missing.py"),
            FlowStep(order=2, file_path="also_missing.py"),
        ],
    )
    assert verify_flows([fake], inventory, graph, []) == []
