from dataclasses import dataclass
import hashlib


@dataclass
class CodeChunk:
    id: str
    content: str
    file_path: str
    start_line: int
    end_line: int
    node_type: str
    symbol_name: str
    language: str

    @staticmethod
    def stable_id(file_path: str, node_type: str, symbol_name: str) -> str:
        raw = f"{file_path}|{node_type}|{symbol_name}"
        return hashlib.sha256(raw.encode()).hexdigest()[:16]

    def embedding_text(self, header: str) -> str:
        return f"{header}\n{self.content}"
