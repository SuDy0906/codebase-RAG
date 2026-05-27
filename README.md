# Codebase RAG Assistant

AST-aware codebase Q&A: tree-sitter chunking, **local** embeddings (BGE), FAISS retrieval, Groq streaming answers with citations.

## Cost model

| Component | Provider | API cost |
|-----------|----------|----------|
| Embeddings | Local `BAAI/bge-small-en-v1.5` (default) | **$0** |
| Chat | Groq `llama-3.3-70b-versatile` | **Paid** (`GROQ_API_KEY`) |

No `OPENAI_API_KEY` required.

**Per-chat usage:** each assistant turn reports prompt/completion tokens and estimated Groq USD via SSE (`type: usage`). Session totals persist in `localStorage` per `repo_id`. Ingest cost stats remain separate (embedding is always $0 locally).

### Retrieval quality (MVP+)

- TSX-safe tree-sitter queries (no `class_declaration` on `.tsx`)
- Local repos copied to `data/repos/{repo_id}/` for snippet serving
- Hybrid retrieval + optional **BGE cross-encoder rerank** (`RERANKER_ENABLED`, `RERANKER_MODEL`)
- File-path hints in questions boost matching chunks; single-file questions expand extra chunks
- `RETRIEVAL_MIN_SCORE` filters weak dense hits; empty retrieval skips Groq
- Stricter answer prompt (citations required, no speculation)

### Alternative local models (`LOCAL_EMBEDDING_MODEL`)

- `BAAI/bge-small-en-v1.5` — default, fast, 384-dim
- `BAAI/bge-large-en-v1.5` — higher quality, 1024-dim (re-index required)
- `mixedbread-ai/mxbai-embed-large-v1` — retrieval-tuned, 1024-dim
- `nomic-ai/nomic-embed-text-v1.5` — long context (~8k tokens); set `MAX_CHUNK_TOKENS=8000`

## Prerequisites

- Python 3.11+
- Node.js 18+
- `GROQ_API_KEY` (chat only)
- ~130MB download on first ingest (BGE small)

## Quick start

### Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
copy .env.local.example .env.local
npm install
npm run dev
```

Open http://localhost:3000. Stream **directly** from FastAPI (`NEXT_PUBLIC_API_URL`) — do not proxy SSE through Next.js.

## Tests

```bash
cd backend
pytest tests/ -v
```

## Smoke test

```bash
# Backend running with GROQ_API_KEY in backend/.env
python scripts/smoke_test.py
```

Asserts chat SSE includes `type: usage` and index metadata includes `repo_root`.

See [BUILD_PLAN.md](./BUILD_PLAN.md) for full architecture.
