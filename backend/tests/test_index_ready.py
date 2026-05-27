from pathlib import Path

from app.config import Settings
from app.retrieval.faiss_store import bm25_exists, index_is_ready, repair_metadata_from_bm25, save_metadata


def test_index_is_ready_with_bm25_only(tmp_path: Path):
    settings = Settings(data_dir=tmp_path / "data")
    repo_id = "abc123"
    idx = settings.indices_dir / repo_id
    idx.mkdir(parents=True)
    (idx / "bm25.pkl").write_bytes(b"stub")

    assert bm25_exists(repo_id, settings)
    assert index_is_ready(repo_id, settings)


def test_repair_metadata_from_bm25(tmp_path: Path):
    import pickle

    from app.models import CodeChunk

    settings = Settings(data_dir=tmp_path / "data")
    repo_id = "repair1"
    chunk = CodeChunk(
        id="c1",
        content="def foo(): pass",
        file_path="main.py",
        start_line=1,
        end_line=1,
        node_type="function",
        symbol_name="foo",
        language="python",
    )
    idx = settings.indices_dir / repo_id
    idx.mkdir(parents=True)
    with (idx / "bm25.pkl").open("wb") as f:
        pickle.dump({"chunks": {chunk.id: chunk}}, f)

    meta = repair_metadata_from_bm25(repo_id, settings)
    assert meta is not None
    assert meta["chunk_count"] == 1
