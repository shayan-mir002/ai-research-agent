# AI Research Agent

A full-stack **RAG (Retrieval-Augmented Generation)** research assistant that answers real-world questions by searching the live web, reading the most relevant pages, and generating a fully cited, structured report — streamed to the browser word by word.

Ask it a researchable question (e.g. *"How does quantum computing work?"*) and it returns a complete, source-grounded report with clickable references. Ask it something non-researchable (*"hello"*, *"2+2=?"*) and it politely redirects you — instantly, with zero wasted LLM calls.

**Stack:** Python (FastAPI) backend · React + Vite + TypeScript frontend · OpenAI-compatible LLM gateway · vector embeddings · ChromaDB · SSE streaming.

---

## Highlights

- **Deterministic RAG pipeline** — no fragile "agent loop". Each run is: gate → classify → search → read → chunk → embed → vector-retrieve → stream report. Predictable speed, predictable cost (~2 chat calls per run).
- **Ground-truth citations** — the model can only write from retrieved chunks; every claim is cited inline as `[1]`, `[2]`… and rendered as clickable links to the source, with a numbered `## References` section appended automatically. Chunks from the same page share one citation number, so markers always match the reference list.
- **Non-research gating** — an instant rule-based gate rejects chit-chat/gibberish with zero LLM calls; ambiguous prompts go through an LLM classifier.
- **Token-by-token streaming, done smoothly** — the report streams over SSE (`status` / `sources` / `token` / `done` events). The UI parses each completed markdown block exactly once (block-level caching) so rendering stays fluid no matter how long the report grows.
- **Parallel page reading** — up to 6 pages fetched concurrently (`ThreadPoolExecutor`), cutting the research phase by 3–5x.
- **Stop button** — cancel any in-flight run from the header; the backend generator terminates as soon as the client disconnects.
- **Chat history** — conversations persist in `localStorage` with a sidebar for switching between past sessions.
- **Retrieval quality tooling** — measure your retriever with Hit@K / MRR (`scripts/eval_retrieval.py`) and inspect exactly what the model sees via `GET /debug/retrieval`.
- **Two retrieval paths** — ephemeral in-memory vector index for live research, plus a **persistent ChromaDB** knowledge base for "ingest once, ask many" workflows.
- **Rate-limit aware** — built-in pacing (`LLM_MIN_INTERVAL`) and retry/backoff keep you under free-tier API caps.
- **Bypasses bot-blocking** — page fetching uses `curl_cffi` browser TLS impersonation with `trafilatura` content extraction.
- **Zero-dependency embeddings fallback** — uses `sentence-transformers` when torch is available; otherwise falls back automatically to a built-in NumPy hashing embedder, so the pipeline runs even without heavy ML dependencies.

---

## How it works

### The research pipeline

```
        ┌─────────────────────────────────────────────────────────────────┐
        │                     research_stream (app/agent.py)              │
        └─────────────────────────────────────────────────────────────────┘

 your question
      │
      ▼
┌──────────────────────┐
│ 1. GATE              │   rule-based: "hello", "who are you", gibberish
│   _looks_chit_chat() │   → rejected instantly, no LLM call
└──────────────────────┘
      │ ambiguous? → classify_topic()  (1 LLM call, true/false)
      ▼
┌──────────────────────┐
│ 2. SEARCH the web    │   one query → up to 10 URLs (DuckDuckGo)
└──────────────────────┘
      ▼
┌──────────────────────┐
│ 3. READ + CHUNK      │   fetch pages in PARALLEL (ThreadPool, curl_cffi
│                      │   + trafilatura), split into ~400-word chunks
└──────────────────────┘
      ▼
┌──────────────────────┐
│ 4. EMBED             │   each chunk → vector (local sentence-transformers
│                      │   or built-in numpy hashing embedder)
└──────────────────────┘
      ▼
┌──────────────────────┐
│ 5. RETRIEVE          │   embed the question → cosine-similarity search
│                      │   → keep the 6 most relevant chunks (top_k)
└──────────────────────┘
      ▼
┌──────────────────────┐
│ 6. GENERATE          │   LLM writes a structured report using ONLY the
│                      │   6 chunks as context, citing [1]…[6] inline
└──────────────────────┘
      ▼
 report body + auto-appended ## References (title → clickable URL)
```

### The two retrieval systems

| | Live research (`research_stream`) | Persistent Q&A (`ask` / `ingest`) |
|---|---|---|
| Index | `_MemIndex` — in-memory numpy, built per request | **ChromaDB** `PersistentClient` on disk (`.data/chroma`) |
| Data | fresh web pages fetched for each question | a corpus you ingest once, reused across questions |
| Lifetime | one request | survives restarts |
| Good for | always-current web research | "chat with my docs", fixed knowledge bases |
| Code | `app/agent.py` | `app/store.py` + `app/retriever.py` |

Both share the same embeddings, chunking, and top-k logic.

---

## Project structure

```
research-agent/
├── app/                     # Python backend
│   ├── agent.py             # RAG pipeline: gate, search, read, retrieve, stream report
│   ├── api.py               # FastAPI app: /research, /research/stream, /ask, /ingest, ...
│   ├── cli.py               # Typer CLI: ingest / ask / research / sources
│   ├── config.py            # settings loaded from .env
│   ├── llm.py               # OpenAI-compatible chat + embeddings client (paced, retried)
│   ├── embeddings.py        # embedder wrapper (API or local sentence-transformers)
│   ├── ingest.py            # fetch_document (curl_cffi) + chunk_document (overlapping)
│   ├── store.py             # ChromaDB vector store
│   ├── retriever.py         # retrieve() + context formatting for the LLM
│   ├── generate.py          # grounded Q&A over the ingested knowledge base
│   └── tools.py             # web_search (DuckDuckGo)
├── frontend/                # React + Vite + TypeScript UI
│   ├── src/
│   │   ├── api.ts           # SSE client
│   │   ├── hooks/useChat.ts # chat state machine, token accumulation
│   │   ├── components/      # chat view, composer, agent message, sidebar
│   │   └── styles.css       # dark theme / typography
│   └── index.html
├── scripts/                 # smoke tests / probing scripts
├── requirements.txt
├── .env.example             # template for configuration (no secrets)
└── start_dev.ps1            # start backend + frontend together (Windows)
```

---

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.13, FastAPI, Uvicorn, Pydantic |
| Frontend | React 18, Vite, TypeScript, `react-markdown` + `remark-gfm` |
| LLM gateway | [Groq](https://groq.com) (`openai/gpt-oss-20b` by default, OpenAI-compatible) |
| Embeddings | local `sentence-transformers`, with a built-in numpy hashing embedder as fallback (no torch needed) |
| Vector store | ChromaDB (persistent) + in-memory numpy index (live research) |
| Web fetch | `curl_cffi` (TLS impersonation) + `trafilatura` |
| Search | DuckDuckGo (`ddgs`) |

---

## Getting started

### Prerequisites

- Python **3.11+**
- Node.js **18+** and npm
- An OpenAI-compatible LLM endpoint (a key + base URL). The project is configured for **Groq** (`https://api.groq.com/openai/v1`) — grab a free key at https://console.groq.com.

### 1. Backend

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # then add your real API key
```

### 2. Frontend

```bash
cd frontend
npm install
```

---

## Configuration

Everything lives in `.env` (copy `.env.example` first). **Never commit `.env`** — it is gitignored.

| Variable | Default | Purpose |
|---|---|---|
| `LLM_BASE_URL` | `https://api.groq.com/openai/v1` | OpenAI-compatible base URL |
| `LLM_API_KEY` | *(required)* | your Groq API key |
| `LLM_MODEL` | `openai/gpt-oss-20b` | chat model (also used for the topic classifier) |
| `EMBEDDINGS_PROVIDER` | `local` | `local` (no API needed) or `api` (gateway `/embeddings`, if it provides one) |
| `LOCAL_EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | local embeddings model (falls back to a built-in numpy embedder if torch is unavailable) |
| `TOP_K` | `6` | number of retrieved chunks fed to the LLM |
| `CHUNK_SIZE` | `400` | chunk size in words |
| `CHUNK_OVERLAP` | `50` | overlap between consecutive chunks |
| `LLM_MIN_INTERVAL` | `2` | min seconds between LLM calls (rate-limit pacing) |
| `DATA_DIR` | `.data` | where ChromaDB, crawls, etc. are stored |

Available Groq chat models include: `openai/gpt-oss-20b`, `openai/gpt-oss-120b`,
`qwen/qwen3.6-27b`, `groq/compound-mini`, `allam-2-7b`. Pick one in the UI
Settings or set `LLM_MODEL`.

---

## Running

```bash
# Terminal 1 — backend
.venv\Scripts\python.exe -m uvicorn app.api:app --port 8000

# Terminal 2 — frontend (http://localhost:5173)
cd frontend
npm run dev
```

Or on Windows run both with `.\start_dev.ps1`.

The frontend proxies `/api/*` to `http://localhost:8000`, so the UI works out of the box.

---

## CLI usage

```bash
# Full research run: search the web, read, and write a cited report
.venv\Scripts\python.exe -m app.cli research "How does RAG reduce hallucination?"

# Grounded Q&A over pages you ingested (persistent ChromaDB path)
.venv\Scripts\python.exe -m app.cli ingest https://example.com/article
.venv\Scripts\python.exe -m app.cli ask "What is RAG?"

# Inspect the knowledge base
.venv\Scripts\python.exe -m app.cli sources
```

---

## API reference

### `GET /health`
Health check + chunk count in the persistent store.
```json
{ "status": "ok", "chunks": 42 }
```

### `POST /research/stream`
The main endpoint — streams research progress over **SSE** (`text/event-stream`).

Request:
```json
{ "question": "How does solar energy work?", "model": null, "max_steps": 8 }
```

Events (each frame is `data: <json>\n\n`):

| type | payload | meaning |
|---|---|---|
| `status` | `{ message }` | phase change: "Checking the topic…", "Searching the web…", etc. |
| `sources` | `{ sources }` | numbered source list, sent before generation so inline `[n]` citations can link live |
| `token` | `{ text }` | a chunk of the report as it is generated |
| `done` | `{ answer, sources }` | final report (incl. `## References`) + source list |
| `error` | `{ message }` | a failure occurred |

### `POST /research`
Non-streaming variant. Returns `{ answer, sub_questions, tool_calls }`.

### `POST /ask`
Grounded RAG answer over the **ingested** knowledge base (ChromaDB). Request: `{ "question": "...", "top_k": 6 }`.

### `POST /ingest`
Add web pages to the persistent store. Request: `{ "urls": ["https://..."] }`. Returns `{ ingested, failed }`.

### `GET /sources`
List ingested sources with chunk counts.

### `GET /debug/retrieval?q=...&k=6`
Inspect retrieval quality over the persistent store — returns the top-k chunks with scores, URLs and text previews. Pair with `scripts/eval_retrieval.py` for Hit@K / MRR metrics:

```bash
python scripts/eval_retrieval.py                 # built-in sample questions
python scripts/eval_retrieval.py my_set.jsonl    # custom golden set
```

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `429` rate-limit errors | raise `LLM_MIN_INTERVAL` in `.env` (e.g. to `5` or `10`) |
| "Cannot reach the backend" | start uvicorn on port `8000` |
| Pages not readable | some sites block bots; the pipeline skips them and continues |
| Torch install issues | not required — embeddings fall back to a built-in numpy embedder automatically; install torch only if you want neural (`sentence-transformers`) embeddings |

---

## Security

- The API key lives only in `.env`, which is excluded via `.gitignore` (`.env`, `.env.*`, `!.env.example`).
- Before pushing, scan for leaked secrets: `git status` and search for `sk-` patterns.
- `config.py` loads everything from environment variables — no hardcoded credentials.

---

## Contributing

1. Fork the repo and create a feature branch.
2. Keep changes focused; run `python -m py_compile app/*.py` and `npm run build` in `frontend/`.
3. Open a pull request describing the change and how you verified it.

---

*Built as a demonstration of a production-shaped RAG research agent: deterministic pipeline, grounded citations, streaming UX, and rate-limit-safe LLM usage.*
