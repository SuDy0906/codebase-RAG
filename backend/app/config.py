from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Monorepo root (parent of backend/)
_REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    groq_api_key: str = ""
    github_token: str = ""
    data_dir: Path = _REPO_ROOT / "data"

    local_embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_device: str = "cpu"
    embedding_provider: str = "huggingface"
    embedding_batch_size: int = 32

    groq_model: str = "llama-3.3-70b-versatile"
    chat_temperature: float = 0.0
    groq_price_per_1m_input: float = 0.59
    groq_price_per_1m_output: float = 0.79

    cors_origins: str = "http://localhost:3000"
    retrieval_mode: str = "hybrid"
    retrieval_k: int = 8
    retrieval_k_dense: int = 12
    retrieval_k_sparse: int = 12
    retrieval_min_score: float = 0.0
    reranker_enabled: bool = True
    reranker_model: str = "BAAI/bge-reranker-base"

    max_file_bytes: int = 524_288
    class_line_threshold: int = 120
    fallback_window_lines: int = 80
    fallback_overlap_lines: int = 20
    max_chunk_tokens: int = 512
    file_expand_max_chunks: int = 12
    analyze_flows_on_ingest: bool = False
    agent_max_steps: int = 5
    agent_max_tool_results: int = 20
    agent_max_snippet_chars: int = 4000
    agent_max_total_context_tokens: int = 12000

    @property
    def repos_dir(self) -> Path:
        return self.data_dir / "repos"

    @property
    def indices_dir(self) -> Path:
        return self.data_dir / "indices"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


def _normalize_data_dir(path: Path) -> Path:
    """Resolve relative DATA_DIR to monorepo data/, not process cwd."""
    if path.is_absolute():
        return path
    return (_REPO_ROOT / path).resolve()


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.data_dir = _normalize_data_dir(settings.data_dir)
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.repos_dir.mkdir(parents=True, exist_ok=True)
    settings.indices_dir.mkdir(parents=True, exist_ok=True)
    return settings
