from __future__ import annotations

import re
from pathlib import Path

from app.config import Settings, get_settings
from app.ingestion.repo_loader import iter_source_files
from app.utils.languages import language_for_path

# file_path -> set of imported file_paths (repo-relative posix)
ImportGraph = dict[str, set[str]]

_PY_FROM = re.compile(r"^\s*from\s+([\w.]+)\s+import", re.MULTILINE)
_PY_IMPORT = re.compile(r"^\s*import\s+([\w.]+)", re.MULTILINE)
_JS_IMPORT = re.compile(
    r"""(?:import\s+.*?from\s+['"]([^'"]+)['"]|import\s+['"]([^'"]+)['"])""",
    re.MULTILINE,
)


def _module_to_candidates(module: str, ext: str) -> list[str]:
    parts = module.split(".")
    bases = [".".join(parts[: i + 1]) for i in range(len(parts))]
    out: list[str] = []
    for base in bases:
        out.append(base.replace(".", "/"))
        out.append(f"{base.replace('.', '/')}/index")
    return out


def _resolve_import(
    importer: Path,
    spec: str,
    repo_root: Path,
    known_files: set[str],
) -> str | None:
    spec = spec.strip().strip("'\"")
    if not spec or spec.startswith(("http:", "https:", "node:")):
        return None

    importer_rel = importer.relative_to(repo_root).as_posix()
    importer_dir = importer.parent

    candidates: list[Path] = []
    if spec.startswith("."):
        base = (importer_dir / spec).resolve()
        candidates.extend([base, base.with_suffix(".py"), base / "__init__.py"])
        for ext in (".ts", ".tsx", ".js", ".jsx", ".go"):
            candidates.append(base.with_suffix(ext))
    else:
        for stem in _module_to_candidates(spec.replace("/", "."), ""):
            candidates.append(repo_root / stem)
            for ext in (".py", ".ts", ".tsx", ".js", ".jsx", ".go"):
                candidates.append(repo_root / f"{stem}{ext}")

    for cand in candidates:
        try:
            if cand.is_file():
                rel = cand.relative_to(repo_root).as_posix()
                if rel in known_files:
                    return rel
            elif cand.is_dir():
                for name in ("index.ts", "index.tsx", "index.js", "__init__.py"):
                    child = cand / name
                    if child.is_file():
                        rel = child.relative_to(repo_root).as_posix()
                        if rel in known_files:
                            return rel
        except ValueError:
            continue
    return None


def _extract_import_specs(source: str, language: str) -> list[str]:
    specs: list[str] = []
    if language == "python":
        for m in _PY_FROM.finditer(source):
            specs.append(m.group(1))
        for m in _PY_IMPORT.finditer(source):
            specs.append(m.group(1).split(".")[0])
    elif language in ("javascript", "typescript", "tsx"):
        for m in _JS_IMPORT.finditer(source):
            spec = m.group(1) or m.group(2)
            if spec:
                specs.append(spec)
    return specs


def build_import_graph(repo_root: Path, settings: Settings | None = None) -> ImportGraph:
    settings = settings or get_settings()
    known_files = {
        p.relative_to(repo_root).as_posix()
        for p in iter_source_files(repo_root, settings)
    }
    graph: ImportGraph = {fp: set() for fp in known_files}

    for abs_path in iter_source_files(repo_root, settings):
        rel = abs_path.relative_to(repo_root).as_posix()
        language = language_for_path(abs_path)
        if not language:
            continue
        try:
            source = abs_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for spec in _extract_import_specs(source, language):
            target = _resolve_import(abs_path, spec, repo_root, known_files)
            if target and target != rel:
                graph[rel].add(target)
    return graph


def reorder_steps_by_imports(
    file_paths: list[str],
    graph: ImportGraph,
) -> list[str]:
    """Reorder so if A imports B, A appears before B (topological sort)."""
    if len(file_paths) <= 1:
        return file_paths

    files_set = set(file_paths)
    indegree = {fp: 0 for fp in file_paths}
    adj: dict[str, list[str]] = {fp: [] for fp in file_paths}

    for src in file_paths:
        for dst in graph.get(src, set()):
            if dst in files_set:
                adj[src].append(dst)
                indegree[dst] += 1

    ready = [fp for fp in file_paths if indegree[fp] == 0]
    ordered: list[str] = []
    while ready:
        ready.sort(key=lambda x: file_paths.index(x))
        node = ready.pop(0)
        ordered.append(node)
        for nxt in adj[node]:
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                ready.append(nxt)

    for fp in file_paths:
        if fp not in ordered:
            ordered.append(fp)
    return ordered
