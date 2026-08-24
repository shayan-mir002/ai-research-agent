from __future__ import annotations

from .store import get_store


def retrieve(query: str, *, top_k: int | None = None) -> list[dict]:
    """Retrieve the most relevant chunks for a query."""
    store = get_store()
    return store.search(query, top_k=top_k)


def format_context(chunks: list[dict], numbers: list[int] | None = None) -> str:
    """Render retrieved chunks as a numbered context block for the LLM.

    `numbers` lets several chunks from the same page share one citation number,
    keeping inline [n] markers consistent with the References list."""
    parts = []
    for i, c in enumerate(chunks):
        n = numbers[i] if numbers else i + 1
        parts.append(f"[{n}] ({c['title']}) {c['url']}\n{c['text']}")
    return "\n\n---\n\n".join(parts)


def format_sources(chunks: list[dict]) -> str:
    seen: dict[str, str] = {}
    for c in chunks:
        seen[c["url"]] = c["title"]
    lines = []
    for url, title in seen.items():
        lines.append(f"- {title}: {url}")
    return "\n".join(lines)
