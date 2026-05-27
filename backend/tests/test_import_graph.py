from pathlib import Path

from app.analysis.import_graph import build_import_graph, reorder_steps_by_imports


def test_build_import_graph_python_imports(tmp_path: Path):
    (tmp_path / "util.py").write_text("X = 1\n", encoding="utf-8")
    (tmp_path / "main.py").write_text("import util\n\ndef main():\n    return util.X\n", encoding="utf-8")

    from app.config import Settings

    settings = Settings(data_dir=tmp_path / "data", max_file_bytes=999999)
    graph = build_import_graph(tmp_path, settings)

    assert "main.py" in graph
    assert "util.py" in graph.get("main.py", set())


def test_reorder_steps_by_imports():
  graph = {
    "a.py": {"b.py"},
    "b.py": {"c.py"},
    "c.py": set(),
  }
  ordered = reorder_steps_by_imports(["c.py", "a.py", "b.py"], graph)
  assert ordered.index("a.py") < ordered.index("b.py")
  assert ordered.index("b.py") < ordered.index("c.py")
