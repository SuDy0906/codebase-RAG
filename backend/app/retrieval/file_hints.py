from __future__ import annotations

import re
from pathlib import PurePosixPath

_PATH_RE = re.compile(
    r"(?:[\w.-]+/)+[\w.-]+\.(?:tsx?|jsx?|py|go|rs|java|cpp|h|cs|rb|php|vue|svelte|md|json|ya?ml|toml|sql|sh)\b",
    re.IGNORECASE,
)
_BARE_FILE_RE = re.compile(
    r"\b([\w.-]+\.(?:tsx?|jsx?|py|go|rs|java|cpp|h|cs|rb|php|vue|svelte|md|json|ya?ml|toml|sql|sh))\b",
    re.IGNORECASE,
)


def extract_file_hints(question: str) -> list[str]:
    """Return normalized path hints (posix-style) from the user question."""
    hints: list[str] = []
    seen: set[str] = set()

    def add(h: str) -> None:
        h = h.replace("\\", "/").lstrip("./")
        key = h.lower()
        if key and key not in seen:
            seen.add(key)
            hints.append(h)

    for m in _PATH_RE.finditer(question):
        add(m.group(0))
    for m in _BARE_FILE_RE.finditer(question):
        add(m.group(1))

    return hints


def file_path_matches_hint(file_path: str, hint: str) -> bool:
    fp = file_path.replace("\\", "/").lower()
    h = hint.replace("\\", "/").lower()
    if fp == h or fp.endswith("/" + h):
        return True
    return PurePosixPath(fp).name == PurePosixPath(h).name
