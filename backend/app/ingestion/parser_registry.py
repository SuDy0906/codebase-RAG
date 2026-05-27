from __future__ import annotations

from functools import lru_cache

from tree_sitter import Language, Parser

import tree_sitter_go as tsgo
import tree_sitter_javascript as tsjs
import tree_sitter_python as tspython
import tree_sitter_typescript as tsts


@lru_cache(maxsize=4)
def get_parser(language: str) -> Parser:
    if language == "python":
        lang = Language(tspython.language())
    elif language == "javascript":
        lang = Language(tsjs.language())
    elif language == "typescript":
        # typescript grammar includes TSX
        lang = Language(tsts.language_typescript())
    elif language == "go":
        lang = Language(tsgo.language())
    else:
        raise ValueError(f"Unsupported language: {language}")
    return Parser(lang)
