from __future__ import annotations

import json
from pathlib import Path

from app.analysis.flow_models import FlowIndex
from app.config import Settings, get_settings


def _index_dir(repo_id: str, settings: Settings) -> Path:
    backend_root = Path(__file__).resolve().parents[2]
    candidates = [
        settings.indices_dir / repo_id,
        backend_root / "data" / "indices" / repo_id,
    ]
    for path in candidates:
        if path.is_dir() and ((path / "bm25.pkl").exists() or (path / "index.faiss").exists()):
            return path
    return settings.indices_dir / repo_id


def flows_path(repo_id: str, settings: Settings | None = None) -> Path:
    settings = settings or get_settings()
    return _index_dir(repo_id, settings) / "flows.json"


def flows_exist(repo_id: str, settings: Settings | None = None) -> bool:
    return flows_path(repo_id, settings).exists()


def load_flows(repo_id: str, settings: Settings | None = None) -> FlowIndex | None:
    path = flows_path(repo_id, settings)
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return FlowIndex.model_validate(data)


def save_flows(index: FlowIndex, settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    path = flows_path(index.repo_id, settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(index.model_dump_json(indent=2), encoding="utf-8")
