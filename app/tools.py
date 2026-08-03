from __future__ import annotations

from .ingest import fetch_document
from .retriever import retrieve


def web_search(query: str, *, max_results: int = 5) -> list[dict]:
    """Search the web and return a list of result dicts (title, url, snippet)."""
    try:
        from ddgs import DDGS
    except ImportError as e:
        raise RuntimeError("Install ddgs: pip install ddgs") from e

    results = []
    with DDGS() as ddgs:
        for r in ddgs.text(query, max_results=max_results):
            results.append(
                {
                    "title": r.get("title", ""),
                    "url": r.get("href", r.get("url", "")),
                    "snippet": r.get("body", ""),
                }
            )
    return results


def fetch_page(url: str) -> str:
    """Fetch a URL and return its cleaned main text."""
    doc = fetch_document(url)
    return doc.text


def query_store(query: str, *, top_k: int | None = None) -> list[dict]:
    """Query the ingested knowledge base."""
    return retrieve(query, top_k=top_k)
