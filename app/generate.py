from __future__ import annotations

import json
import re

from . import llm
from .retriever import format_context, format_sources, retrieve

_URL_RE = re.compile(r"(?<!\]\()(https?://[^\s\)\]>]+)")


def linkify_urls(text: str) -> str:
    """Convert bare URLs in text into clickable markdown links with a text label.

    Already-formatted markdown links (https://example.com inside [t](url)) are
    left untouched. Bare URLs become [domain](url).
    """

    def _repl(m: re.Match) -> str:
        url = m.group(1)
        while url and url[-1] in ".,;:!?'\"":
            url = url[:-1]
        if not url:
            return m.group(0)
        try:
            domain = url.split("/")[2]
        except IndexError:
            domain = url
        domain = re.sub(r"^www\.", "", domain)
        return f"[{domain}]({url})"

    return _URL_RE.sub(_repl, text)

SYSTEM_PROMPT = """You are an AI research assistant. You answer questions strictly using the
provided research context (retrieved from web pages). Follow these rules:
1. Base every claim on the context. Cite sources inline as [1], [2], ... matching the numbered sources.
2. If the context does not contain the answer, say so clearly instead of guessing.
3. Be precise, structured, and concise. Use short paragraphs or bullet lists.
4. Separate factual claims from interpretation/analysis.
"""


def answer(question: str, *, top_k: int | None = None, show_context: bool = False) -> dict:
    chunks = retrieve(question, top_k=top_k)
    if not chunks:
        return {"answer": "No documents ingested yet. Run `python -m app.cli ingest` first."}

    context = format_context(chunks)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Research context:\n{context}\n\n"
                f"Question: {question}\n\n"
                "Answer using the context and cite sources as [1], [2], etc."
            ),
        },
    ]
    answer_text = llm.chat(messages)
    return {
        "answer": linkify_urls(answer_text),
        "sources": format_sources(chunks),
        "context": context if show_context else None,
    }


def classify_topic(question: str, model: str | None = None) -> bool:
    """Decide if a prompt is a researchable topic (no sub-questions are generated).

    Non-research prompts (chit-chat, greetings, opinion, math, coding, ...) return False.
    """
    prompt = (
        "You are a classifier. Decide whether the input is a topic that requires web "
        "research (an informative question about a real-world subject). If it is "
        "chit-chat, greetings, self-introduction, a personal opinion, a math or coding "
        "problem, or any other non-research request, it is NOT researchable. "
        'Return ONLY a JSON object: {"is_researchable": true|false}.\n\n'
        f"User input: {question}"
    )
    raw = llm.json_mode([{"role": "user", "content": prompt}], model=model)
    try:
        data = json.loads(raw)
        return bool(data.get("is_researchable", True))
    except Exception:
        return True  # assume researchable on any parse failure
