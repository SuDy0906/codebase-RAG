from pathlib import Path

EXTENSION_LANGUAGE: dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".go": "go",
}

SUPPORTED_EXTENSIONS = set(EXTENSION_LANGUAGE)

SKIP_DIRS = {
    "node_modules", ".git", "venv", ".venv", "dist", "build",
    "__pycache__", ".next", "coverage", ".tox",
}


def language_for_path(path: Path) -> str | None:
    return EXTENSION_LANGUAGE.get(path.suffix.lower())
