from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from app.config import Settings, get_settings
from app.models import CodeChunk


@dataclass
class FileInventory:
    file_path: str
    language: str
    category: str
    chunks: list[CodeChunk] = field(default_factory=list)


@dataclass
class RepoInventory:
    repo_id: str
    repo_root: Path
    files: dict[str, FileInventory]

    @property
    def all_files(self) -> list[str]:
        return sorted(self.files)

    @property
    def all_chunks(self) -> list[CodeChunk]:
        out: list[CodeChunk] = []
        for f in self.files.values():
            out.extend(f.chunks)
        return out


def category_for_path(path: str) -> str:
    low = path.lower()
    if "middleware" in low:
        return "auth"
    if low.endswith("manifest.json") or "extension" in low or "content" in low or "background" in low:
        return "extension"
    if "/api/" in low or "\\api\\" in low or "route." in low or "routes" in low:
        return "api"
    if low.endswith((".tsx", ".jsx")) or "/components/" in low or "/app/" in low:
        return "ui"
    if any(k in low for k in ("db", "database", "schema", "model", "store", "faiss", "bm25")):
        return "data"
    if any(k in low for k in ("ingest", "chunk", "indexer", "repo_loader")):
        return "ingest"
    if any(k in low for k in ("retriev", "rag", "chain", "prompt", "groq", "llm")):
        return "rag"
    if any(k in low for k in ("config", "settings", ".env")):
        return "config"
    return "code"


async def build_inventory(repo_id: str, repo_root: Path, settings: Settings | None = None) -> RepoInventory:
    from app.retrieval import bm25_store

    settings = settings or get_settings()
    bm25_data = await bm25_store.load_bm25_async(repo_id, settings)
    chunks: dict[str, CodeChunk] = bm25_data.get("chunks", {}) if bm25_data else {}
    files: dict[str, FileInventory] = {}
    for chunk in chunks.values():
        inv = files.setdefault(
            chunk.file_path,
            FileInventory(
                file_path=chunk.file_path,
                language=chunk.language,
                category=category_for_path(chunk.file_path),
            ),
        )
        inv.chunks.append(chunk)
    for inv in files.values():
        inv.chunks.sort(key=lambda c: c.start_line)
    return RepoInventory(repo_id=repo_id, repo_root=repo_root, files=files)
