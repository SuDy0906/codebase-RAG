from pathlib import Path
p = Path(r"c:\Users\Suryadeep Singh\Downloads\codebase-RAG\backend\app\ingestion\ast_chunker.py")
text = p.read_text(encoding="utf-8")
old = "        from tree_sitter import Query\n        query = Query(parser.language, query_s)\n        captures = query.captures(tree.root_node)"
new = "        from tree_sitter import Query, QueryCursor\n        query = Query(parser.language, query_s)\n        cap_map = QueryCursor(query).captures(tree.root_node)"
text = text.replace(old, new)
old2 = """    cap_map: dict[str, list] = {}
    if isinstance(captures, dict):
        cap_map = captures
    else:
        for node, name in captures:
            cap_map.setdefault(name, []).append(node)

"""
text = text.replace(old2, "\n")
marker = "    # Attach embedding headers"
if marker in text:
    a, b = text.split(marker, 1)
    b = b.split("    fixed: list[CodeChunk] = []", 1)[1]
    text = a + "    fixed: list[CodeChunk] = []" + b
p.write_text(text, encoding="utf-8")
print("ok")