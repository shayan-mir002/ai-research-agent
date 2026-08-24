from __future__ import annotations

import json
from typing import Iterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from .agent import research, research_stream
from .config import settings
from .generate import answer
from .ingest import chunk_document, fetch_document
from .retriever import retrieve
from .store import get_store

app = FastAPI(title="Research Agent API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    question: str
    top_k: int | None = Field(default=None, ge=1, le=20)


class ResearchRequest(BaseModel):
    question: str
    model: str | None = None
    max_steps: int = Field(default=8, ge=1, le=20)


class IngestRequest(BaseModel):
    urls: list[str]


class IngestResponse(BaseModel):
    ingested: int
    failed: list[str]


class AskResponse(BaseModel):
    answer: str
    sources: str


class ResearchResponse(BaseModel):
    answer: str
    sub_questions: list[str]
    tool_calls: list[dict]


class Source(BaseModel):
    url: str
    title: str
    chunks: int


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "chunks": get_store().count()}


@app.get("/debug/retrieval")
def debug_retrieval(q: str, k: int = 6) -> dict:
    """Inspect what the retriever returns for a query over the persistent store —
    useful for eyeballing retrieval quality (scores, sources, chunk text)."""
    hits = retrieve(q, top_k=max(1, min(k, 20)))
    return {
        "query": q,
        "results": [
            {
                "score": round(h["score"], 4),
                "url": h["url"],
                "title": h["title"],
                "preview": h["text"][:300],
            }
            for h in hits
        ],
    }


@app.get("/sources", response_model=list[Source])
def sources() -> list[Source]:
    return [Source(**s) for s in get_store().sources()]


@app.post("/ingest", response_model=IngestResponse)
def do_ingest(req: IngestRequest) -> IngestResponse:
    settings.ensure_dirs()
    store = get_store()
    total = 0
    failed: list[str] = []
    for url in req.urls:
        try:
            doc = fetch_document(url)
            total += store.add_documents(chunk_document(doc))
        except Exception:
            failed.append(url)
    return IngestResponse(ingested=total, failed=failed)


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest) -> AskResponse:
    result = answer(req.question, top_k=req.top_k)
    return AskResponse(answer=result["answer"], sources=result["sources"])


@app.post("/research", response_model=ResearchResponse)
def do_research(req: ResearchRequest) -> ResearchResponse:
    result = research(req.question, max_steps=req.max_steps, model=req.model)
    return ResearchResponse(
        answer=result["answer"],
        sub_questions=result["sub_questions"],
        tool_calls=result["tool_calls"],
    )


@app.post("/research/stream")
def do_research_stream(req: ResearchRequest) -> StreamingResponse:
    def gen() -> Iterator[str]:
        try:
            for ev in research_stream(
                req.question, max_steps=req.max_steps, model=req.model
            ):
                yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
        except Exception as e:  # noqa: BLE001
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")
