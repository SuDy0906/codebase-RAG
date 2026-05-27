from app.models import CodeChunk
from app.utils.file_tree import stats_by_file_from_chunks


def _chunk(file_path: str, content: str, chunk_id: str = "c1") -> CodeChunk:
    return CodeChunk(
        id=chunk_id,
        file_path=file_path,
        content=content,
        start_line=1,
        end_line=1,
        node_type="function",
        symbol_name="fn",
        language="python",
    )


def test_stats_by_file_from_chunks_aggregates():
    chunks = {
        "a": _chunk("extension/inject.js", "hello world", "a"),
        "b": _chunk("extension/inject.js", "more text here", "b"),
        "c": _chunk("backend/main.py", "def main(): pass", "c"),
    }
    stats = stats_by_file_from_chunks(chunks)
    assert set(stats.keys()) == {"extension/inject.js", "backend/main.py"}
    assert stats["extension/inject.js"]["chunks"] == 2
    assert stats["extension/inject.js"]["tokens"] > 0
    assert stats["backend/main.py"]["chunks"] == 1


def test_stats_by_file_from_chunks_empty():
    assert stats_by_file_from_chunks({}) == {}
