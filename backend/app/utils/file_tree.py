from __future__ import annotations

from app.models import CodeChunk
from app.utils.token_cost import count_tokens


def stats_by_file_from_chunks(chunks: dict[str, CodeChunk]) -> dict[str, dict[str, int]]:
    """Aggregate chunk and token counts per file_path."""
    per_file: dict[str, list[int]] = {}
    for c in chunks.values():
        t = count_tokens(c.content)
        per_file.setdefault(c.file_path, []).append(t)

    return {
        fp: {"chunks": len(token_list), "tokens": sum(token_list)}
        for fp, token_list in per_file.items()
    }
