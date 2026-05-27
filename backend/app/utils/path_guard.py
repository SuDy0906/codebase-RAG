import os
from pathlib import Path

from fastapi import HTTPException


def resolve_repo_file(repo_root: Path, file_path: str) -> Path:
    if not file_path or file_path.startswith(("/", "\\")):
        raise HTTPException(status_code=403, detail="Invalid file path")
    normalized = file_path.replace("\\", "/")
    if ".." in normalized.split("/"):
        raise HTTPException(status_code=403, detail="Invalid file path")

    repo_root = repo_root.resolve()
    requested = (repo_root / normalized).resolve()
    try:
        common = os.path.commonpath([str(repo_root), str(requested)])
    except ValueError:
        raise HTTPException(status_code=403, detail="Invalid file path") from None
    if common != str(repo_root):
        raise HTTPException(status_code=403, detail="Invalid file path")
    if not requested.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return requested
