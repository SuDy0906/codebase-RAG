from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, SystemMessage

SYSTEM_PROMPT = """You are a codebase assistant. Answer ONLY using the numbered context snippets below.

Rules:
- Every factual claim MUST cite a snippet using [n] matching the snippet number.
- Do NOT invent file paths, symbols, APIs, or behavior not present in the snippets.
- If the answer is not supported by the snippets, say exactly: "Not found in the provided snippets."
- Do not speculate or guess. Prefer quoting short relevant lines when helpful.
- Be concise and technical."""

HUMAN_TEMPLATE = """{history_block}Context snippets:
{context}

Question: {question}

Answer with [n] citations for each claim:"""


def format_history(history: list[dict] | None) -> str:
    if not history:
        return ""
    lines = ["Previous conversation:"]
    for msg in history[-6:]:
        role = msg.get("role", "user")
        label = "User" if role == "user" else "Assistant"
        content = (msg.get("content") or "")[:800]
        lines.append(f"{label}: {content}")
    lines.append("")
    return "\n".join(lines) + "\n"


def format_docs(docs: list[Document]) -> str:
    parts = []
    for i, doc in enumerate(docs, start=1):
        fp = doc.metadata.get("file_path", "?")
        sl = doc.metadata.get("start_line", "?")
        el = doc.metadata.get("end_line", "?")
        sym = doc.metadata.get("symbol_name", "")
        header = f"[{i}] {fp}:{sl}-{el}"
        if sym:
            header += f" ({sym})"
        parts.append(f"{header}\n{doc.page_content}")
    return "\n\n---\n\n".join(parts)


def build_chat_messages(
    context: str,
    question: str,
    history: list[dict] | None = None,
) -> list:
    history_block = format_history(history)
    human = HUMAN_TEMPLATE.format(
        history_block=history_block,
        context=context,
        question=question,
    )
    return [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=human),
    ]
