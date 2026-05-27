from app.analysis.flow_validation import validate_and_normalize_flows


def test_validate_drops_unknown_files_and_reorders():
  known = {
    "backend/app/api/ingest.py",
    "backend/app/ingestion/indexer.py",
    "backend/app/main.py",
  }
  graph = {
    "backend/app/main.py": {"backend/app/api/ingest.py"},
    "backend/app/api/ingest.py": {"backend/app/ingestion/indexer.py"},
    "backend/app/ingestion/indexer.py": set(),
  }
  raw = [
    {
      "id": "ingest",
      "name": "Ingest",
      "summary": "Pipeline",
      "steps": [
        {"file_path": "backend/app/ingestion/indexer.py", "explanation": "Index"},
        {"file_path": "backend/app/api/ingest.py", "explanation": "API"},
        {"file_path": "backend/app/main.py", "explanation": "App"},
        {"file_path": "ghost/missing.py", "explanation": "Skip"},
      ],
    }
  ]
  flows = validate_and_normalize_flows(raw, known, graph)
  assert len(flows) == 1
  paths = [s.file_path for s in flows[0].steps]
  assert "ghost/missing.py" not in paths
  assert paths[0] == "backend/app/main.py"
  assert paths[-1] == "backend/app/ingestion/indexer.py"


def test_validate_requires_at_least_two_steps():
  known = {"a.py", "b.py"}
  raw = [{"name": "Tiny", "steps": [{"file_path": "a.py", "explanation": "only"}]}]
  assert validate_and_normalize_flows(raw, known) == []
