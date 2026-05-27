from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from urllib.parse import urlparse

from git import Repo

from app.config import Settings, get_settings
from app.utils.languages import SKIP_DIRS, SUPPORTED_EXTENSIONS, language_for_path

_COPY_IGNORE = shutil.ignore_patterns(
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "dist",
    "build",
    ".next",
)


def repo_id_from_source(source: str) -> str:
    normalized = source.strip().rstrip("/").lower()
    return hashlib.sha256(normalized.encode()).hexdigest()[:16]


def _mirror_local_repo(source: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(source, dest, ignore=_COPY_IGNORE)


def clone_or_use_path(source: str, settings: Settings) -> tuple[Path, str]:
    repo_id = repo_id_from_source(source)
    dest = settings.repos_dir / repo_id
    if source.startswith("http://") or source.startswith("https://"):
        if dest.exists():
            return dest, repo_id
        dest.parent.mkdir(parents=True, exist_ok=True)
        kwargs = {"depth": 1}
        if settings.github_token:
            parsed = urlparse(source)
            auth_url = f"https://{settings.github_token}@{parsed.netloc}{parsed.path}"
            Repo.clone_from(auth_url, dest, **kwargs)
        else:
            Repo.clone_from(source, dest, **kwargs)
        return dest, repo_id

    path = Path(source).resolve()
    if not path.is_dir():
        raise ValueError(f"Local path does not exist: {source}")
    _mirror_local_repo(path, dest)
    return dest, repo_id


def get_repo_root(repo_id: str, settings: Settings | None = None) -> Path:
    """Resolved repo root for snippet reads (from metadata or default path)."""
    from app.retrieval.faiss_store import load_metadata

    settings = settings or get_settings()
    meta = load_metadata(repo_id, settings)
    if meta and meta.get("repo_root"):
        return Path(meta["repo_root"])
    return settings.repos_dir / repo_id


def iter_source_files(repo_root: Path, settings: Settings):
    for path in repo_root.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        try:
            if path.stat().st_size > settings.max_file_bytes:
                continue
        except OSError:
            continue
        yield path


def scan_repository(repo_root: Path, settings: Settings) -> dict:
    files = list(iter_source_files(repo_root, settings))
    langs: dict[str, int] = {}
    for f in files:
        lang = language_for_path(f)
        if lang:
            langs[lang] = langs.get(lang, 0) + 1
    return {
        "file_count": len(files),
        "languages": langs,
    }
