from __future__ import annotations

import re
from pathlib import Path

from app.config import Settings, get_settings
from app.ingestion.parser_registry import get_parser
from app.models import CodeChunk
from app.utils.languages import language_for_path

# Queries per language (tree-sitter query syntax)
QUERIES: dict[str, str] = {
    "python": """
(function_definition name: (identifier) @name) @node
(class_definition name: (identifier) @name) @node
""",
    "javascript": """
(function_declaration name: (identifier) @name) @node
(method_definition name: (property_identifier) @name) @node
(class_declaration name: (identifier) @name) @node
(arrow_function) @node
(variable_declarator name: (identifier) @name value: (arrow_function) @arrow) @node
""",
    "typescript": """
(function_declaration name: (identifier) @name) @node
(method_definition name: (property_identifier) @name) @node
(class_declaration name: (identifier) @name) @node
(arrow_function) @node
(variable_declarator name: (identifier) @name value: (arrow_function) @arrow) @node
""",
    "go": """
(function_declaration name: (identifier) @name) @node
(method_declaration name: (field_identifier) @name) @node
(type_declaration (type_spec name: (type_identifier) @name)) @node
""",
    "tsx": """
(function_declaration name: (identifier) @name) @node
(method_definition name: (property_identifier) @name) @node
(arrow_function) @node
(variable_declarator name: (identifier) @name value: (arrow_function) @arrow) @node
""",
}


def _line_of(source: bytes, byte_offset: int) -> int:
    return source[:byte_offset].count(b"\n") + 1


def _slice(source: bytes, start_byte: int, end_byte: int) -> tuple[str, int, int]:
    text = source[start_byte:end_byte].decode("utf-8", errors="replace")
    start_line = _line_of(source, start_byte)
    end_line = _line_of(source, end_byte)
    return text, start_line, end_line


def _header(language: str, node_type: str, symbol_name: str, file_path: str) -> str:
    return f"{language} {node_type} {symbol_name} in {file_path}"


def _node_type_for_capture(capture_name: str, node) -> str:
    t = node.type
    if capture_name == "arrow" or t == "arrow_function":
        return "arrow_function"
    if "method" in t:
        return "method"
    if "class" in t or t == "type_declaration":
        return "class"
    if "function" in t:
        return "function"
    return t


def _symbol_from_captures(captures: dict, node, source: bytes, file_path: Path, start_line: int) -> str:
    if "name" in captures:
        n = captures["name"][0]
        return source[n.start_byte : n.end_byte].decode("utf-8", errors="replace")
    if node.type == "arrow_function":
        return f"anonymous@L{start_line}"
    return f"{file_path.stem}@L{start_line}"


def line_window_fallback(
    source: str,
    rel_path: str,
    language: str,
    settings: Settings,
) -> list[CodeChunk]:
    lines = source.splitlines(keepends=True)
    chunks: list[CodeChunk] = []
    window = settings.fallback_window_lines
    overlap = settings.fallback_overlap_lines
    step = max(1, window - overlap)
    i = 0
    basename = Path(rel_path).name
    while i < len(lines):
        block = lines[i : i + window]
        if not block:
            break
        start_line = i + 1
        end_line = i + len(block)
        body = "".join(block)
        symbol = f"{basename}:L{start_line}"
        node_type = "module_fallback"
        chunk_id = CodeChunk.stable_id(rel_path, node_type, symbol)
        header = _header(language, node_type, symbol, rel_path)
        chunks.append(
            CodeChunk(
                id=chunk_id,
                content=body,
                file_path=rel_path,
                start_line=start_line,
                end_line=end_line,
                node_type=node_type,
                symbol_name=symbol,
                language=language,
            )
        )
        i += step
    return chunks


def chunk_file(abs_path: Path, repo_root: Path, settings: Settings | None = None) -> list[CodeChunk]:
    settings = settings or get_settings()
    rel_path = abs_path.relative_to(repo_root).as_posix()
    language = language_for_path(abs_path)
    if not language:
        return []

    source_bytes = abs_path.read_bytes()
    source = source_bytes.decode("utf-8", errors="replace")

    suffix = abs_path.suffix.lower()
    if suffix == ".tsx":
        import tree_sitter_typescript as tsts
        from tree_sitter import Language, Parser

        parser = Parser(Language(tsts.language_tsx()))
        query_key = "tsx"
    else:
        parser = get_parser(language)
        query_key = language

    tree = parser.parse(source_bytes)
    query_s = QUERIES.get(query_key, "")
    if not query_s:
        return line_window_fallback(source, rel_path, language, settings)

    try:
        from tree_sitter import Query, QueryCursor
        query = Query(parser.language, query_s)
        cap_map = QueryCursor(query).captures(tree.root_node)
    except Exception:
        return line_window_fallback(source, rel_path, language, settings)

    chunks: list[CodeChunk] = []
    seen: set[tuple[int, int]] = set()

    # captures is dict[str, list[Node]] in tree-sitter 0.22+

    for cap_name, nodes in cap_map.items():
        if cap_name not in ("node", "arrow"):
            continue
        for node in nodes:
            key = (node.start_byte, node.end_byte)
            if key in seen:
                continue
            seen.add(key)
            body, start_line, end_line = _slice(source_bytes, node.start_byte, node.end_byte)
            line_count = end_line - start_line + 1
            node_captures = {}
            # find name child
            name_node = None
            for child in node.children:
                if child.type in ("identifier", "property_identifier", "type_identifier", "field_identifier"):
                    name_node = child
                    break
            if name_node:
                node_captures["name"] = [name_node]
            node_type = _node_type_for_capture(cap_name, node)
            symbol = _symbol_from_captures(node_captures, node, source_bytes, abs_path, start_line)

            if node_type == "class" and line_count > settings.class_line_threshold:
                # class header only + methods inside handled by separate captures
                pass

            chunk_id = CodeChunk.stable_id(rel_path, node_type, symbol)
            chunks.append(
                CodeChunk(
                    id=chunk_id,
                    content=body,
                    file_path=rel_path,
                    start_line=start_line,
                    end_line=end_line,
                    node_type=node_type,
                    symbol_name=symbol,
                    language=language,
                )
            )

    if not chunks:
        return line_window_fallback(source, rel_path, language, settings)

    fixed: list[CodeChunk] = []
    for c in chunks:
        header = _header(c.language, c.node_type, c.symbol_name, c.file_path)
        fixed.append(
            CodeChunk(
                id=c.id,
                content=f"{header}\n{c.content}",
                file_path=c.file_path,
                start_line=c.start_line,
                end_line=c.end_line,
                node_type=c.node_type,
                symbol_name=c.symbol_name,
                language=c.language,
            )
        )
    return fixed


def chunk_repository(repo_root: Path, settings: Settings | None = None) -> list[CodeChunk]:
    from app.ingestion.repo_loader import iter_source_files

    settings = settings or get_settings()
    all_chunks: list[CodeChunk] = []
    for path in iter_source_files(repo_root, settings):
        try:
            all_chunks.extend(chunk_file(path, repo_root, settings))
        except Exception:
            rel = path.relative_to(repo_root).as_posix()
            lang = language_for_path(path) or "unknown"
            source = path.read_text(encoding="utf-8", errors="replace")
            all_chunks.extend(line_window_fallback(source, rel, lang, settings))
    return all_chunks
