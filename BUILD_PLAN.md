---
name: Codebase RAG Assistant
overview: "Greenfield monorepo: AST chunking, local embeddings (sentence-transformers), FAISS RAG, Groq chat. MVP+ adds hybrid retrieval, cost estimator (Groq-only USD), live citations."
todos:
  - id: scaffold
    content: "Scaffold monorepo: backend/ (FastAPI + requirements) and frontend/ (Next.js App Router) with .env.example files"
    status: pending
  - id: ast-chunker
    content: "AST chunker: official tree-sitter wheels, stable chunk IDs, arrow/JSX, line-window module_fallback, fixtures + ID-stability tests"
    status: pending
  - id: ingest-pipeline
    content: Build repo_loader, token_cost (chunk stats + Groq USD), indexer (HuggingFace local embed + FAISS)
    status: pending
  - id: local-embeddings
    content: "HuggingFaceEmbeddings: default BAAI/bge-small-en-v1.5, BGE query prefix, optional Ollama for Nomic"
    status: completed
  - id: rag-chain
    content: Wire LangChain FAISS retriever, citation prompt, Groq streaming LCEL chain
    status: pending
  - id: fastapi-routes
    content: "FastAPI routes + utils/sse.py anti-buffer headers, snippet path guard, CORS, error handling"
    status: pending
  - id: nextjs-ui
    content: Build Next.js ingest panel (progress + token stats) and chat panel (streaming + source citations)
    status: pending
  - id: docs-test
    content: README setup guide + smoke test script for end-to-end ingest and query
    status: pending
  - id: hybrid-retrieval
    content: "MVP+: sparse-only BM25 + RRF fusion, asyncio.to_thread pickle load"
    status: pending
  - id: cost-simulator
    content: "MVP+: POST /ingest/estimate dry-run (scan + chunk + token/cost preview before confirm)"
    status: pending
  - id: live-citations
    content: "MVP+: stream sources early in chat SSE + inline citation chips + snippet drawer on click"
    status: pending
  - id: rag-quality-tokens
    content: "RAG quality: TSX query, local repo copy, rerank/file boost, stricter prompt, per-chat Groq token SSE + UI"
    status: completed
---

# Codebase RAG Assistant — Implementation Plan

Greenfield build (empty workspace). No existing code to extend.

## Architecture

```mermaid
flowchart TB
  subgraph frontend [Next.js]
    UI[Chat + Ingest UI]
  end
  subgraph api [FastAPI]
    IngestAPI["POST /ingest SSE"]
    ChatAPI["POST /chat SSE"]
    StatusAPI["GET /index/repo_id/status"]
  end
  subgraph core [Python Core]
    Scanner[Repo Scanner]
    AST[tree-sitter Chunker]
    Embed[Local Embeddings]
    FAISS[FAISS Index]
    LC[LangChain Retriever + LCEL]
    Groq[Groq Llama 3.3 70B]
    Tokens[tiktoken Cost Tracker]
  end
  UI --> IngestAPI
  UI --> ChatAPI
  IngestAPI --> Scanner --> AST --> Embed --> FAISS
  AST --> Tokens
  ChatAPI --> LC
  LC --> FAISS
  LC --> BM25[BM25 Keyword Index]
  LC --> Groq
  EstimateAPI["POST /ingest/estimate"]
  UI --> EstimateAPI
  EstimateAPI --> Scanner
  EstimateAPI --> AST
```

## Scope: MVP vs MVP+

| Feature | MVP (core) | MVP+ (impressive, still realistic) |
|---------|------------|-------------------------------------|
| **Hybrid Retrieval** | Dense FAISS only (`k=8`) | BM25 sparse index + FAISS dense, fused with **Reciprocal Rank Fusion (RRF)** |
| **Cost Simulator** | Token/cost stats **after** ingest completes | **Dry-run estimate** before indexing: scan → chunk → tiktoken → USD breakdown, user confirms |
| **Live Citations** | Citation prompt + `sources` event at end of chat SSE | **Sources streamed first** (before tokens) + inline `[1]` chips in message + click-to-expand code snippet |

MVP ships first; MVP+ is the same sprint immediately after routes work (adds ~1–2 days, no new infra).

## Embedding & cost model (updated)

| Component | Provider | Cost |
|-----------|----------|------|
| **Embeddings (ingest + query)** | **Local** — `sentence-transformers` via LangChain `HuggingFaceEmbeddings` | **$0 API** — one-time model download; CPU/GPU compute only |
| **Chat LLM** | Groq `llama-3.3-70b-versatile` | **Paid** — per token on Groq |

OpenAI is **not** used for embeddings. `OPENAI_API_KEY` is **not required**.

**Default local model:** `BAAI/bge-small-en-v1.5` — best default for this project (MTEB-strong, fast on CPU, 384-dim FAISS-friendly). Override via `LOCAL_EMBEDDING_MODEL`.

### Local embedding model catalog (free, competitive)

All models load via **`HuggingFaceEmbeddings`** (`langchain-huggingface` + `sentence-transformers`) unless noted. **$0 API**; pay only in disk, RAM, and CPU/GPU time.

| Model | Hugging Face ID | Dim | Speed (CPU) | Best for |
|-------|-----------------|-----|-------------|----------|
| **BGE small (recommended default)** | `BAAI/bge-small-en-v1.5` | 384 | Ultra-fast | **Default MVP** — top MTEB tier, tiny FAISS footprint, ideal with hybrid BM25 |
| **BGE large** | `BAAI/bge-large-en-v1.5` | 1024 | Slower | Maximum retrieval quality when CPU/RAM allow; re-index required if switching dim |
| **Mixedbread large** | `mixedbread-ai/mxbai-embed-large-v1` | 1024 | Moderate | Search/retrieval-tuned; strong alternative to BGE large |
| **Nomic (long context)** | `nomic-ai/nomic-embed-text-v1.5` | 768 | Moderate | **Long chunks** (up to ~8k tokens) — large `module_fallback` / big class bodies; trust_remote_code=True |

**When to pick which:**
- **Most repos:** `BAAI/bge-small-en-v1.5` — speed + quality balance for AST-sized chunks.
- **Quality over speed:** `BAAI/bge-large-en-v1.5` or `mixedbread-ai/mxbai-embed-large-v1`.
- **Oversized chunks (rare):** `nomic-ai/nomic-embed-text-v1.5` — reduces truncation pain on line-window fallbacks; still keep 8k cap in chunker for sanity.

**BGE query instruction (required for retrieval quality):** Prefix queries at search time:

```text
Represent this sentence for searching relevant passages: {user_question}
```

Implement in `faiss_store.py` / `retriever.py` via `query_encode` wrapper or LangChain `encode_kwargs` / custom retriever — **documents (code chunks) are embedded as-is**; **only the user question** gets the prefix (BGE convention).

**Optional Ollama path for Nomic:** `EMBEDDING_PROVIDER=ollama` + `OLLAMA_EMBEDDING_MODEL=nomic-embed-text` — use if Hugging Face load fails or you already run Ollama; same FAISS index format only if dimension matches.

**FAISS rule:** One `repo_id` index = one embedding model + dimension. Changing `LOCAL_EMBEDDING_MODEL` requires **full re-ingest** (do not mix 384-dim and 1024-dim vectors).

**Env vars:**

```env
LOCAL_EMBEDDING_MODEL=BAAI/bge-small-en-v1.5
EMBEDDING_DEVICE=cpu          # or cuda
EMBEDDING_PROVIDER=huggingface  # huggingface | ollama
EMBEDDING_BATCH_SIZE=32       # lower on CPU for large models
```

**Cost Simulator / TokenStats UI:**
- Ingest estimate: chunk count, token count (informational), **`embedding_usd: 0`**, optional **~ingest time** (local CPU)
- Chat estimate: **Groq USD only** (`estimate_query_cost`)
- Label clearly: *"Embeddings run locally — no OpenAI charges"*

**Implementation note:** Code scaffolded with `OpenAIEmbeddings` must be migrated to `HuggingFaceEmbeddings` + `langchain-huggingface` + `sentence-transformers` (see todo `local-embeddings`).

## Engineering hardening (pre-build)

Four blind spots patched before coding starts. Treat these as **blocking** requirements, not optional notes.

### 1. tree-sitter dependency trap (Phase 2)

**Do not use** `tree-sitter-languages` (unofficial wrapper; breaks on tree-sitter v0.21+ / Apple Silicon / some glibc builds).

**Use official language wheels** with core `tree-sitter` (pin `tree-sitter>=0.25,<0.26` on Windows for prebuilt wheels; `0.22–0.24` may require source build):

| Language | Package |
|----------|---------|
| Python | `tree-sitter-python` |
| JS / JSX / TS / TSX | `tree-sitter-javascript` + `tree-sitter-typescript` |
| Go | `tree-sitter-go` |

`languages.py` loads grammars via each wheel’s `language()` / `Language` API — no bundled multi-lang binary.

### 2. SSE proxy buffering (Phase 5 & 6)

FastAPI SSE must set anti-buffer headers on **every** stream (`/ingest`, `/chat`):

```python
SSE_HEADERS = {
    "Cache-Control": "no-cache, no-transform",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",  # Nginx
}
```

**Frontend:** stream from FastAPI **directly** via `NEXT_PUBLIC_API_URL` (`fetch` + `ReadableStream` or `EventSource`). Do **not** proxy SSE through Next.js API routes or Vercel rewrites — those buffer the body. Document this in README.

### 3. BM25 size & event-loop safety (MVP+)

- BM25 corpus = **sparse text only**: `"{symbol_name} {node_type} {file_path}"` + first line of embedding header — **not** full chunk bodies.
- Target `bm25.pkl` &lt; few MB; load in &lt;5 ms.
- Load/unload `bm25.pkl` via `asyncio.to_thread()` (or `run_in_executor`) so pickle I/O never blocks the FastAPI event loop.
- `rank-bm25` has no incremental updates — full rebuild on each ingest (acceptable for MVP+).

### 4. Stable chunk IDs (Phase 2 → future incremental re-index)

- **ID:** `hash(file_path + node_type + symbol_name)` — line numbers are **volatile metadata only**.
- Same symbol after refactor keeps the same `chunk_id`; update `start_line` / `end_line` on re-ingest.

### 5. Path traversal on `/snippet` (Phase 5)

Resolve `file_path` under `data/repos/{repo_id}/` using `pathlib.Path.resolve()` + `os.path.commonpath`; reject `..`, absolute paths, and paths outside the repo root (403).

### 6. `module_fallback` must not blow the embedding window (Phase 2)

If parse fails on a large file, **do not** emit one giant chunk. Fall back to **line-window chunking** (~80 lines, 20-line overlap, `node_type=module_fallback`, `symbol_name=<filename>:L{start}`). Cap any single chunk at embedding model context (8k tokens safe default).

## Repository layout

```
codebase-rag/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── api/ingest.py, chat.py, estimate.py
│   │   ├── ingestion/repo_loader.py, ast_chunker.py, indexer.py
│   │   ├── retrieval/faiss_store.py, bm25_store.py, hybrid_retriever.py
│   │   ├── generation/prompts.py, chain.py
│   │   └── utils/token_cost.py, languages.py, sse.py
│   ├── data/                    # gitignored
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── app/page.tsx, components/
│   │       CostSimulator.tsx, CitationChip.tsx, SnippetDrawer.tsx
│   ├── package.json
│   └── .env.local.example
├── scripts/smoke_test.py
└── README.md
```

## Tech stack (locked)

| Layer | Choice |
|-------|--------|
| AST | `tree-sitter` + official wheels (`tree-sitter-python`, `tree-sitter-javascript`, `tree-sitter-typescript`, `tree-sitter-go`) — **not** `tree-sitter-languages` |
| Vectors | faiss-cpu + LangChain FAISS |
| Embeddings | **Local:** `langchain-huggingface` — default **`BAAI/bge-small-en-v1.5`**; alt: `bge-large`, `mxbai-embed-large-v1`, `nomic-embed-text-v1.5` |
| LLM | Groq `llama-3.3-70b-versatile` via `langchain-groq` (**paid**, only external API) |
| Orchestration | LangChain LCEL + retriever |
| Sparse search | `rank-bm25` (MVP+) persisted alongside FAISS |
| API | FastAPI + SSE |
| UI | Next.js 14+ App Router |

## Phase 1 — Scaffold monorepo

- Create `backend/` with FastAPI app skeleton, `requirements.txt`, `backend/.env.example`
- Create `frontend/` with `create-next-app` (App Router, TypeScript, Tailwind optional for minimal dark UI)
- Root `.gitignore`: `data/`, `.env`, `node_modules`, `__pycache__`, FAISS artifacts
- Env vars: `GROQ_API_KEY`, `LOCAL_EMBEDDING_MODEL` (default `BAAI/bge-small-en-v1.5`), `EMBEDDING_DEVICE`, `EMBEDDING_PROVIDER`, `EMBEDDING_BATCH_SIZE`, `GITHUB_TOKEN` (optional), `DATA_DIR`, `GROQ_MODEL`, `CORS_ORIGINS` — **no `OPENAI_API_KEY`**
- Dependencies: `sentence-transformers`, `langchain-huggingface`, `torch` (CPU ok); `einops` if required by Nomic; remove `langchain-openai`
- Pin in `requirements.txt`: `tree-sitter>=0.22,<0.24` + official language wheels (see hardening §1)

**`config.py`** — pydantic-settings for all paths and model IDs; default `DATA_DIR=./data`.

**`utils/sse.py`** — shared `StreamingResponse` factory with `SSE_HEADERS` (hardening §2).

## Phase 2 — AST chunker + tests (first core logic)

**`languages.py`** — map extensions → official `Language` from wheels (§ Engineering hardening); MVP: `.py`, `.js`, `.jsx`, `.ts`, `.tsx`, `.go`.

**`ast_chunker.py`** — `CodeChunk` dataclass:

```python
@dataclass
class CodeChunk:
    id: str              # stable: sha256(file_path + node_type + symbol_name) — NO start_line
    content: str         # header + source (full body for FAISS embedding)
    file_path: str
    start_line: int      # volatile metadata; updated on re-ingest
    end_line: int
    node_type: str       # function | method | class | arrow_function | module_fallback
    symbol_name: str
    language: str
```

**Chunking rules:**
- One chunk per function/method (body + docstring + decorators)
- Class: single chunk if ≤120 lines; else header chunk + per-method chunks
- **JS/TS arrow functions & anonymous callbacks:** explicit query for `arrow_function`, `lexical_declaration` (const x = () =>), nested in JSX — assign `node_type=arrow_function`, derive `symbol_name` from parent variable or `anonymous@L{line}`
- Parse failure → **line-window fallback** (not whole-file): ~80 lines / 20 overlap, `node_type=module_fallback`, `symbol_name={basename}:L{start}`; cap per chunk at **model max** (512 tokens for BGE small default; up to 8k if `LOCAL_EMBEDDING_MODEL` is Nomic)
- Embedding header prefix: `"{language} {node_type} {symbol_name} in {file_path}\n"` + code

**tree-sitter queries (per language):**
- Python: `function_definition`, `class_definition`
- JS/TS: `function_declaration`, `method_definition`, `class_declaration`, `arrow_function`, `variable_declarator` (arrow RHS)
- Go: `function_declaration`, `method_declaration`, `type_declaration` (structs)

**Tests:** `backend/tests/fixtures/` — one `.py`, one `.tsx` (nested arrow/JSX), one `.go`; assert `symbol_name`, line ranges, chunk counts, **stable `id` unchanged when only line offset shifts** (fixture with inserted blank lines above a function).

## Phase 3 — Ingest pipeline

**`repo_loader.py`**
- Input: GitHub URL or local path
- Shallow clone to `data/repos/{repo_id}/` (`repo_id` = sanitized URL hash)
- Walk with allowlist extensions; skip `node_modules`, `.git`, `venv`, `dist`, `build`, `__pycache__`, files >500 KB
- Return scan summary: file count, languages, skipped paths

**`token_cost.py`**
- tiktoken (or model tokenizer) counts per chunk — **informational only** for ingest
- **`embedding_usd: 0`** always; **`groq_estimated_usd`** for sample chat queries
- Expose stats for ingest SSE + UI `TokenStats`

**`indexer.py` + `faiss_store.py`**
- Lazy-load `HuggingFaceEmbeddings` once per process (first run downloads model — ~130MB for BGE small)
- `model_kwargs={"device": ...}`, `encode_kwargs={"normalize_embeddings": True}` (recommended for BGE/mxbai)
- **Query path:** prepend BGE search instruction to `question` only before `similarity_search`
- Batch embed (`EMBEDDING_BATCH_SIZE`, default 32 on CPU)
- Store `embedding_model` + `embedding_dim` in `metadata.json` beside FAISS to reject mismatched loads
- `FAISS.from_documents()` with metadata: `file_path`, `start_line`, `end_line`, `node_type`, `symbol_name`, `language`, `chunk_id`
- Persist to `data/indices/{repo_id}/` (LangChain save/load)
- Lazy-load index per `repo_id` on chat

## Phase 4 — RAG chain (LangChain)

**`retriever.py` (MVP)** — load FAISS, `similarity_search_with_score`, default `k=8`.

**`hybrid_retriever.py` (MVP+)** — Hybrid Retrieval:
- BM25 indexes **sparse fields only** (`symbol_name`, `node_type`, `file_path`) — maps `chunk_id` → full FAISS doc at fusion time (see hardening §3)
- Persist `bm25.pkl` next to FAISS; load via `asyncio.to_thread()` on chat requests
- At query time: dense top-`k_dense=12` + sparse top-`k_sparse=12` → **RRF** → top `k=8`
- Env: `RETRIEVAL_MODE=hybrid|dense` (default `hybrid` once MVP+ lands)
- Dependency: `rank-bm25`; no Elasticsearch required

**`prompts.py`** — citation-enforcing system + user template; format docs as:

```
Context {i}: File: {file_path} (Lines {start_line}-{end_line})
{page_content}
```

**`chain.py`** — LCEL:

```
RunnablePassthrough.assign(context=retriever | format_docs) | prompt | ChatGroq(streaming=True)
```

- Stream tokens via async generator
- **MVP:** emit `sources` in final SSE event
- **MVP+ Live Citations:** emit `sources` **first** (immediately after retrieval, before first token) so UI can render citation chips while answer streams

## Phase 4b — Cost Simulator (MVP+)

**`POST /ingest/estimate`** — no embed run, no API spend:
1. Clone or scan source (same as ingest, can reuse shallow clone cache)
2. Run AST chunker on all files
3. `token_cost.estimate_job(chunks)` → chunks, tokens, **`embedding_usd: 0`**, optional `estimated_ingest_seconds` (heuristic from chunk count)
4. Return JSON in <30s for typical repos

**Frontend `CostSimulator.tsx`:**
- "Estimate" shows: chunks, tokens, **"Embedding: free (local)"**, **Groq chat $/1k queries** (slider)
- Do not label ingest as OpenAI cost

**`token_cost.py` extensions:**
- Remove OpenAI embedding rate table (or keep deprecated, unused)
- `estimate_query_cost(avg_tokens_per_query)` — Groq $/1M tokens (display only)

## Phase 5 — FastAPI routes

| Method | Path | Behavior |
|--------|------|----------|
| GET | `/health` | Liveness |
| POST | `/ingest/estimate` | **MVP+** JSON cost simulator (no embed) |
| POST | `/ingest` | SSE: clone → parse → embed → done + token stats |
| GET | `/index/{repo_id}/status` | chunk count, path, last ingest time |
| GET | `/snippet` | **MVP+** code slice; **path sanitized** via `commonpath` under `data/repos/{repo_id}/` |
| POST | `/chat` | SSE via `utils/sse.py` headers; **MVP+** `sources` first, then tokens |

- CORS for `http://localhost:3000`
- All SSE routes use `SSE_HEADERS` (hardening §2)
- Global handlers: missing index, bad URL, **Groq API key** errors (chat only), unsupported language, **path traversal (403)**
- Ingest body: `{ "source": "https://github.com/..." }` or `{ "source": "/local/path" }`

**`GET /snippet` security (required):**
```python
repo_root = (DATA_DIR / "repos" / repo_id).resolve()
requested = (repo_root / file_path).resolve()
if os.path.commonpath([str(repo_root), str(requested)]) != str(repo_root):
    raise HTTPException(403, "Invalid file path")
```

**SSE event shape (ingest):**
```json
{"stage": "clone|chunk|embed|done", "message": "...", "progress": 0.0-1.0}
```

**SSE event shape (chat):**
```json
{"type": "sources", "sources": [{"id": 1, "file_path", "start_line", "end_line", "symbol_name", "preview": "first 2 lines..."}]}
{"type": "token", "content": "..."}
{"type": "done"}
```
Sources event is **first** in MVP+ (Live Citations).

## Phase 6 — Next.js UI

**`IngestPanel.tsx`**
- GitHub URL input + Index button
- **`CostSimulator.tsx` (MVP+):** Estimate → review table → confirm Index
- `fetch(`${NEXT_PUBLIC_API_URL}/ingest`)` + `ReadableStream` — **direct to FastAPI**, never via Next.js proxy (hardening §2)
- Progress steps: Cloning → Chunking → Embedding → Ready
- `TokenStats.tsx`: per-file + total tokens/cost (post-ingest; estimate table pre-ingest)

**`ChatPanel.tsx` + `MessageList.tsx`**
- Message history, streaming assistant text
- **`CitationChip.tsx` + `SnippetDrawer.tsx` (MVP+):** numbered chips `[1]` `[2]` appear as soon as `sources` SSE arrives; click opens drawer with full snippet from `GET /snippet`
- MVP fallback: static chips under message after stream ends
- Parse assistant text for `[n]` references and link to chip ids (regex on stream buffer)
- Empty state until index exists
- `NEXT_PUBLIC_API_URL` → FastAPI

## Phase 7 — Docs and smoke test

**`README.md`**
- Prerequisites: Python 3.11+, Node 18+, **`GROQ_API_KEY`** (chat only); first ingest downloads embedding model (~130MB for BGE small; ~1GB+ for large variants)
- README table: when to use BGE small vs large vs mxbai vs Nomic (link to this catalog)
- Setup: `cd backend && pip install -r requirements.txt && uvicorn app.main:app --reload`
- Frontend: `cd frontend && npm install && npm run dev`
- Example: index a small public repo, sample questions

**`scripts/smoke_test.py`**
- POST ingest on tiny public repo (or fixtures)
- POST chat, assert SSE completes with `sources`

## Implementation order

**MVP**
1. Scaffold + config + `.env.example`; pin `tree-sitter` + official language wheels in `requirements.txt`
2. `languages.py` + `ast_chunker.py`: stable IDs, arrow/JSX extraction, line-window `module_fallback`; fixtures + ID-stability test
3. Repo loader + token_cost + indexer + FAISS persist
4. Dense retriever + prompts + Groq streaming chain (CLI smoke first)
5. `utils/sse.py` + FastAPI routes with anti-buffer headers; snippet path guard stub if needed later
6. Next.js UI: **direct** FastAPI SSE URLs; basic source chips at end
7. README (SSE direct-call note) + smoke script

**MVP+** (immediately after MVP smoke passes)
8. Cost Simulator: `/ingest/estimate` + `CostSimulator.tsx`
9. Hybrid Retrieval: sparse-only BM25 + `asyncio.to_thread` load + RRF fusion
10. Live Citations: sources-first SSE, secured `GET /snippet`, `CitationChip` + `SnippetDrawer`
11. Extend smoke test: estimate → ingest → hybrid chat with early sources + snippet 403 on `../` escape

## Key decisions

- **Official tree-sitter wheels** — avoid `tree-sitter-languages` binary trap
- **AST over naive line chunking** — primary quality lever; line-window fallback only on parse failure
- **Stable chunk IDs** — `path + node_type + symbol_name`; lines are metadata for citations and V2 incremental re-index
- **FAISS in-process** — disk under `data/`; no external vector DB for MVP
- **One index per repo_id** — multi-repo via separate `data/indices/{repo_id}/`
- **Local embeddings** — $0 API ingest; Groq is the only paid external service (chat)
- **Local path ingest** — documented: only when backend runs on same machine
- **Hybrid via RRF** — BM25 on symbols/headers only; async pickle load; no extra services
- **SSE direct to FastAPI** — no Next.js proxy buffering
- **Cost Simulator** — dry-run uses same chunker as ingest so estimate matches reality
- **Live Citations** — sources-before-tokens SSE + snippet endpoint; no WebSocket needed

## Risks

| Risk | Mitigation |
|------|------------|
| `tree-sitter-languages` breakage | Official per-lang wheels; pin `tree-sitter` version |
| SSE appears batched in UI | `SSE_HEADERS` + client calls FastAPI directly, not Next proxy |
| BM25 blocks event loop | Sparse corpus only; `asyncio.to_thread` for pickle I/O |
| Chunk ID drift on refactor | ID excludes `start_line`; lines in metadata only |
| Giant `module_fallback` chunk | Line-window fallback (~80 lines, 8k token cap) |
| `/snippet` path traversal | `resolve()` + `commonpath` guard under `data/repos/{repo_id}/` |
| tree-sitter gaps | MVP Py/JS/Go only; explicit unsupported in API/UI |
| Large repos / slow ingest | 500 KB file cap; local embed is CPU-bound — show chunk count + time estimate |
| First-run model download | Cache under `~/.cache/huggingface`; document size per model in README |
| Wrong embedding model loaded | `metadata.json` stores `embedding_model` + `dim`; 400 on chat if mismatch |
| BGE retrieval quality | Apply query instruction prefix at search time only |
| Groq chat cost | Cost simulator shows Groq USD only; embeddings always $0 |
| Groq model rename | `GROQ_MODEL` env var |
