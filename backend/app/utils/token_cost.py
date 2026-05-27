from __future__ import annotations

from dataclasses import dataclass, field

import tiktoken

from app.config import Settings, get_settings
from app.models import CodeChunk

SECONDS_PER_CHUNK_CPU = 0.05


@dataclass
class FileTokenStats:
    file_path: str
    chunks: int
    tokens: int


@dataclass
class JobTokenStats:
    total_tokens: int = 0
    total_chunks: int = 0
    embedding_usd: float = 0.0
    estimated_groq_usd: float = 0.0
    estimated_ingest_seconds: float = 0.0
    per_file: list[FileTokenStats] = field(default_factory=list)

    @property
    def estimated_usd(self) -> float:
        return self.estimated_groq_usd

    def to_dict(self) -> dict:
        return {
            "total_tokens": self.total_tokens,
            "total_chunks": self.total_chunks,
            "embedding_usd": self.embedding_usd,
            "estimated_groq_usd": round(self.estimated_groq_usd, 4),
            "estimated_usd": round(self.estimated_groq_usd, 4),
            "estimated_ingest_seconds": round(self.estimated_ingest_seconds, 1),
            "embedding_note": "Local model — no API charges",
            "per_file": [
                {"file_path": f.file_path, "chunks": f.chunks, "tokens": f.tokens}
                for f in self.per_file
            ],
        }


@dataclass
class ChatTurnUsage:
    question_tokens: int
    context_tokens: int
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_usd: float

    def to_dict(self) -> dict:
        return {
            "question_tokens": self.question_tokens,
            "context_tokens": self.context_tokens,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
            "estimated_usd": round(self.estimated_usd, 6),
        }


def count_tokens(text: str) -> int:
    enc = tiktoken.get_encoding("cl100k_base")
    return len(enc.encode(text))


def estimate_chat_cost(
    prompt_tokens: int,
    completion_tokens: int,
    settings: Settings | None = None,
) -> float:
    settings = settings or get_settings()
    input_cost = (prompt_tokens / 1_000_000) * settings.groq_price_per_1m_input
    output_cost = (completion_tokens / 1_000_000) * settings.groq_price_per_1m_output
    return input_cost + output_cost


def build_chat_turn_usage(
    question: str,
    context: str,
    prompt_text: str,
    completion: str,
    settings: Settings | None = None,
) -> ChatTurnUsage:
    settings = settings or get_settings()
    question_tokens = count_tokens(question)
    context_tokens = count_tokens(context)
    prompt_tokens = count_tokens(prompt_text)
    completion_tokens = count_tokens(completion)
    total = prompt_tokens + completion_tokens
    usd = estimate_chat_cost(prompt_tokens, completion_tokens, settings)
    return ChatTurnUsage(
        question_tokens=question_tokens,
        context_tokens=context_tokens,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total,
        estimated_usd=usd,
    )


def estimate_job(
    chunks: list[CodeChunk],
    settings: Settings | None = None,
    sample_query_tokens: int = 500,
) -> JobTokenStats:
    settings = settings or get_settings()
    per_file_map: dict[str, list[int]] = {}
    for c in chunks:
        t = count_tokens(c.content)
        per_file_map.setdefault(c.file_path, []).append(t)

    stats = JobTokenStats()
    for fp, token_list in sorted(per_file_map.items()):
        ft = FileTokenStats(file_path=fp, chunks=len(token_list), tokens=sum(token_list))
        stats.per_file.append(ft)
        stats.total_chunks += ft.chunks
        stats.total_tokens += ft.tokens

    stats.embedding_usd = 0.0
    stats.estimated_groq_usd = estimate_chat_cost(0, sample_query_tokens, settings)
    stats.estimated_ingest_seconds = stats.total_chunks * SECONDS_PER_CHUNK_CPU
    return stats
