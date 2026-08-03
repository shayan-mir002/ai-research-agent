from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

import trafilatura

try:
    from curl_cffi import requests as http
except ImportError:  # pragma: no cover
    import httpx as http

from .config import settings


@dataclass
class Document:
    id: str
    url: str
    title: str
    text: str


def _doc_id(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:16]


def _extract(url: str) -> tuple[str, str]:
    """Return (title, main_text) for a web page."""
    kwargs: dict = {"timeout": 30}
    if hasattr(http, "impersonate"):
        kwargs["impersonate"] = "chrome"
        kwargs["allow_redirects"] = True
    else:
        kwargs["follow_redirects"] = True
        kwargs["headers"] = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36"
            )
        }
    resp = http.get(url, **kwargs)
    resp.raise_for_status()
    html = resp.text
    title = trafilatura.extract(html, include_comments=False, include_tables=False)
    if title is None:
        raise ValueError(f"No extractable content from {url}")
    title_m = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
    page_title = title_m.group(1).strip() if title_m else url
    return page_title, title


def fetch_document(url: str) -> Document:
    """Fetch a URL and return a cleaned Document."""
    title, text = _extract(url)
    return Document(id=_doc_id(url), url=url, title=title, text=text)


def chunk_text(text: str) -> list[str]:
    """Split text into overlapping chunks on paragraph/word boundaries."""
    paragraphs = re.split(r"\n\s*\n", text)
    chunks: list[str] = []
    buffer: list[str] = []
    buffer_len = 0
    overlap = settings.chunk_overlap
    target = settings.chunk_size

    def flush(words: list[str]) -> None:
        chunks.append(" ".join(words))

    for para in paragraphs:
        words = para.split()
        if not words:
            continue
        if buffer_len + len(words) <= target:
            buffer.append(para)
            buffer_len += len(words)
            continue
        # flush current buffer, keeping a tail overlap
        if buffer:
            flush(buffer)
        carry = buffer[-1].split()[-overlap:] if overlap and buffer else []
        buffer = list(carry)
        buffer_len = len(buffer)
        # a single paragraph larger than target must be hard-split
        if len(words) > target:
            for i in range(0, len(words), target - overlap):
                piece = words[i : i + target]
                flush(piece)
            continue
        buffer.append(para)
        buffer_len += len(words)
    if buffer:
        flush(buffer)
    return [c for c in chunks if len(c.split()) >= 20]


def chunk_document(doc: Document) -> list[dict[str, str]]:
    """Split a Document into chunk records with metadata."""
    records = []
    for i, chunk in enumerate(chunk_text(doc.text)):
        records.append(
            {
                "doc_id": doc.id,
                "url": doc.url,
                "title": doc.title,
                "chunk_index": str(i),
                "text": chunk,
            }
        )
    return records
