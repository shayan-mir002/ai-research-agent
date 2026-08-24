from __future__ import annotations

import re
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np

from . import llm
from .embeddings import get_embedder
from .generate import classify_topic, linkify_urls
from .ingest import chunk_document, fetch_document
from .retriever import format_context
from .tools import web_search

NOT_RESEARCH_REPLY = (
    "I'm a research assistant, so I can only help by researching real topics on the web. "
    "Please give me a specific topic to research (for example: \"How does quantum computing "
    "work?\" or \"What are the causes of climate change?\")."
)

# Instant rule-based gate: clearly non-research messages are rejected without any LLM call.
_CHIT_CHAT = {
    "hi", "hello", "hey", "heyy", "hey there", "hi there", "hi agent", "hello agent",
    "hola", "yo", "sup", "howdy", "what's up", "whats up", "wassup", "good morning",
    "good afternoon", "good evening", "good night", "good day", "how are you",
    "how r u", "how are you doing", "how do you do", "bye", "goodbye", "cya", "see ya",
    "see you", "later", "ok", "okay", "kk", "k", "thanks", "thank you", "thx", "ty",
    "thank you so much", "much appreciated", "help", "test", "testing", "ping",
    "hello there", "hi there", "are you there", "you there",
    "tell me something", "tell me something interesting", "give me a topic",
    "suggest a topic", "anything", "nothing", "idk", "random", "something",
}

_ABOUT_PATTERNS = re.compile(
    r"(who are you|who made you|who created you|what are you|what can you do|"
    r"what do you do|how do you work|how do you function|are you a (bot|robot|human|ai)|"
    r"introduce yourself|what is your name|your name|who is your creator|"
    r"what are you made of|tell me about yourself)"
)

_GIBBERISH_RE = re.compile(r"^[^a-z0-9]*$|^[a-z]{1,2}$")


def _looks_chit_chat(question: str) -> bool:
    """Fast, zero-LLM check for obvious non-research prompts."""
    text = (question or "").strip()
    if not text:
        return True
    lower = text.lower()
    compact = re.sub(r"[^a-z0-9 ]", " ", lower)
    compact = re.sub(r"\s+", " ", compact).strip()
    if compact in _CHIT_CHAT:
        return True
    if _GIBBERISH_RE.match(compact) and compact not in _CHIT_CHAT:
        return True
    if _ABOUT_PATTERNS.search(lower) and len(compact.split()) <= 9:
        return True
    return False

MAX_PAGES = 6
MAX_CHARS_PER_PAGE = 6000
RETRIEVE_K = 6
EMBED_BATCH = 256

RAG_SYSTEM_PROMPT = """You are an AI research assistant. You answer questions strictly using the
research context provided below, which was retrieved from real web pages.

Rules:
1. Base every claim on the context and cite the numbered sources inline as [1], [2], ...
2. If the context does not contain the answer to some part, say so clearly instead of guessing.
3. Write a complete, well-structured report: start with a one-paragraph executive summary,
   then cover all the important aspects of the topic in clearly labeled sections using ## headings.
4. Be precise and factual. Do NOT include a 'References' section at the end — it is added
   for you automatically. Never output bare URLs.
"""


def _numbered_sources(chunks: list[dict]) -> list[dict]:
    """Unique sources in first-appearance order — these become [1], [2], ..."""
    out: list[dict] = []
    seen: set[str] = set()
    for c in chunks:
        if c["url"] not in seen:
            seen.add(c["url"])
            out.append({"url": c["url"], "title": (c.get("title") or "").strip()})
    return out


_REF_HEADING = re.compile(r"(?m)^\s*(?:#{1,6}\s+)?\*{0,2}References\*{0,2}\s*:?\s*$")


def _strip_model_references(text: str) -> str:
    """Cut everything from a 'References' heading onward (the model must not emit
    its own reference list — the agent appends a clean one after the report)."""
    m = _REF_HEADING.search(text)
    return text[: m.start()].rstrip() if m else text.rstrip()


def _references(sources: list[dict]) -> str:
    """Build the numbered References block (indices match inline [n] citations)."""
    lines = []
    for i, s in enumerate(sources, 1):
        title = s.get("title") or s["url"]
        lines.append(f"{i}. [{title}]({s['url']})")
    return "\n".join(lines)


def _grounded_report_stream(
    question: str,
    chunks: list[dict],
    model: str | None = None,
) -> Iterator[str]:
    """Stream a structured report grounded in the retrieved chunks (token by token).

    Chunks from the same page share one citation number, so the inline [n]
    markers always line up with the numbered References block."""
    sources = _numbered_sources(chunks)
    num_of = {s["url"]: i + 1 for i, s in enumerate(sources)}
    context = format_context(chunks, [num_of[c["url"]] for c in chunks])
    user = (
        f"Research context (retrieved from real web pages):\n{context}\n\n"
        f"Topic/Question: {question}\n\n"
        "Write the complete report now."
    )
    messages = [
        {"role": "system", "content": RAG_SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]
    yield from llm.complete_stream(messages=messages, model=model)


class _MemIndex:
    """Minimal in-memory vector index for one research run (pure RAG)."""

    def __init__(self) -> None:
        self.embedder = get_embedder()
        self._texts: list[str] = []
        self._meta: list[dict] = []
        self._vecs: list[list[float]] = []

    def add_many(self, texts: list[str], metas: list[dict]) -> None:
        for i in range(0, len(texts), EMBED_BATCH):
            self._vecs.extend(self.embedder.embed(texts[i : i + EMBED_BATCH]))
        self._texts.extend(texts)
        self._meta.extend(metas)

    def search(self, query: str, top_k: int) -> list[dict]:
        n = len(self._texts)
        if n == 0:
            return []
        q = np.array(self.embedder.embed_one(query), dtype=np.float32)
        q = q / (np.linalg.norm(q) + 1e-9)
        vecs = np.array(self._vecs, dtype=np.float32)
        vecs = vecs / (np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-9)
        sims = vecs @ q
        order = np.argsort(-sims)[:top_k]
        return [
            {
                "text": self._texts[i],
                "url": self._meta[i]["url"],
                "title": self._meta[i]["title"],
                "score": float(sims[i]),
            }
            for i in order
        ]


def research_stream(
    question: str, *, max_steps: int = 8, model: str | None = None
) -> Iterator[dict]:
    """Run a RAG research pipeline, yielding progress events for the UI.

    Steps: gate the topic -> search the web -> read pages -> embed & vector
    retrieve the most relevant chunks -> stream a grounded report. References
    are appended to the report itself.

    Events:
      {"type": "action", "tool": "...", "args": {...}}
      {"type": "status", "message": "..."}
      {"type": "token", "text": "..."}
      {"type": "done", "answer": "...", "sources": [...]}
      {"type": "error", "message": "..."}
    """
    # 0. Gate: obvious chit-chat / vague input is rejected instantly (no LLM call),
    #    then ambiguous prompts go through the LLM classifier.
    if _looks_chit_chat(question):
        yield {
            "type": "done",
            "answer": NOT_RESEARCH_REPLY,
            "sub_questions": [],
            "sources": [],
        }
        return

    yield {"type": "status", "message": "Checking the topic…"}
    try:
        is_researchable = classify_topic(question, model=model)
    except Exception:
        is_researchable = True
    if not is_researchable:
        yield {
            "type": "done",
            "answer": NOT_RESEARCH_REPLY,
            "sub_questions": [],
            "sources": [],
        }
        return

    # 1. Harvest: search the web for the topic.
    yield {"type": "status", "message": "Searching the web…"}
    urls: dict[str, str] = {}
    try:
        for r in web_search(question, max_results=10):
            url = r.get("url") or ""
            if url and url not in urls and len(urls) < MAX_PAGES:
                urls[url] = (r.get("title") or "").strip() or url
    except Exception as e:
        yield {"type": "status", "message": f"Search failed ({e})"}

    if not urls:
        yield {
            "type": "done",
            "answer": "No web sources could be found for this question. Try rewording it.",
            "sub_questions": [],
            "sources": [],
        }
        return

    # 2. Read: fetch the promising pages in full — in parallel.
    yield {"type": "status", "message": "Reading sources…"}
    page_list = list(urls)[:MAX_PAGES]
    docs = []
    with ThreadPoolExecutor(max_workers=min(6, len(page_list))) as pool:
        futures = {pool.submit(fetch_document, u): u for u in page_list}
        for fut in as_completed(futures):
            url = futures[fut]
            try:
                doc = fut.result()
                docs.append(doc)
                urls[url] = doc.title or urls[url]
            except Exception as e:
                yield {"type": "status", "message": f"Could not read {url} ({e})"}

    if not docs:
        yield {
            "type": "done",
            "answer": (
                "Pages were found but none could be read. The search results may have "
                "pointed to sites that block automated access. Try a more specific question."
            ),
            "sub_questions": [],
            "sources": [],
        }
        return

    # 3. Index + retrieve: chunk the pages, embed them and the query, then
    #    vector-search for the most relevant passages (the RAG retrieval step).
    yield {"type": "status", "message": "Retrieving evidence…"}
    chunks: list[dict] = []
    for doc in docs:
        doc.text = doc.text[:MAX_CHARS_PER_PAGE]
        chunks.extend(chunk_document(doc))
    if not chunks:
        yield {
            "type": "done",
            "answer": "Pages were read but contained no usable text.",
            "sub_questions": [],
            "sources": [],
        }
        return

    index = _MemIndex()
    index.add_many(
        [c["text"] for c in chunks],
        [{"url": c["url"], "title": c["title"]} for c in chunks],
    )
    retrieved = index.search(question, top_k=RETRIEVE_K)

    # 4. Generate: stream the report grounded strictly in the retrieved chunks.
    sources = _numbered_sources(retrieved)
    yield {"type": "sources", "sources": sources}
    yield {"type": "status", "message": "Writing the report…"}
    body_parts: list[str] = []
    buf = ""
    last_flush = time.monotonic()
    try:
        for delta in _grounded_report_stream(question, retrieved, model):
            body_parts.append(delta)
            buf += delta
            if len(buf) >= 60 or time.monotonic() - last_flush >= 0.25:
                yield {"type": "token", "text": buf}
                buf = ""
                last_flush = time.monotonic()
        if buf:
            yield {"type": "token", "text": buf}
    except Exception as e:
        yield {"type": "error", "message": f"Report generation failed: {e}"}
        return

    answer = linkify_urls(
        _strip_model_references("".join(body_parts)) + "\n\n## References\n" + _references(sources)
    )
    yield {
        "type": "done",
        "answer": answer,
        "sub_questions": [],
        "sources": sources,
    }


def research(question: str, *, max_steps: int = 8, model: str | None = None) -> dict:
    """Non-streaming wrapper around research_stream."""
    result: dict = {
        "answer": "",
        "sub_questions": [],
        "tool_calls": [],
        "sources": [],
    }
    for ev in research_stream(question, max_steps=max_steps, model=model):
        if ev["type"] == "action":
            result["tool_calls"].append({"tool": ev["tool"], "args": ev["args"]})
        elif ev["type"] == "done":
            result["answer"] = ev["answer"]
            result["sub_questions"] = ev.get("sub_questions", [])
            result["sources"] = ev.get("sources", [])
        elif ev["type"] == "error":
            result["answer"] = f"Error: {ev['message']}"
    return result
