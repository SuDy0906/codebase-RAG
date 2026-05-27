import pytest
from pathlib import Path

from app.models import CodeChunk
from app.ingestion.ast_chunker import chunk_file

FIXTURES = Path(__file__).parent / "fixtures"


def test_python_function_chunk():
    chunks = chunk_file(FIXTURES / "sample.py", FIXTURES)
    names = {c.symbol_name for c in chunks}
    assert "greet" in names
    assert all(c.id == CodeChunk.stable_id(c.file_path, c.node_type, c.symbol_name) for c in chunks)


def test_stable_id_ignores_line_shift(tmp_path):
    p = tmp_path / "m.py"
    p.write_text("def foo():\n    return 1\n", encoding="utf-8")
    c1 = chunk_file(p, tmp_path)
    p.write_text("\n\n\ndef foo():\n    return 1\n", encoding="utf-8")
    c2 = chunk_file(p, tmp_path)
    ids1 = [c.id for c in c1 if c.symbol_name == "foo"]
    ids2 = [c.id for c in c2 if c.symbol_name == "foo"]
    assert ids1 and ids2 and ids1[0] == ids2[0]


def test_go_chunks():
    chunks = chunk_file(FIXTURES / "sample.go", FIXTURES)
    assert any(c.language == "go" for c in chunks)


def test_tsx_symbol_chunks_not_module_fallback():
    chunks = chunk_file(FIXTURES / "sample.tsx", FIXTURES)
    node_types = {c.node_type for c in chunks}
    assert "module_fallback" not in node_types
    symbols = {c.symbol_name for c in chunks}
    assert "multiply" in symbols or "add" in symbols
