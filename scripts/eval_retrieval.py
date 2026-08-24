"""Retrieval quality evaluation (no LLM calls needed).

Builds a small golden set of questions with known-relevant source URL fragments,
runs the same retrieval pipeline the agent uses (search -> fetch -> chunk ->
embed -> rank), and reports Hit@K, MRR and per-query rankings.

Usage:
    python scripts/eval_retrieval.py                 # built-in sample set
    python scripts/eval_retrieval.py my_set.jsonl   # custom golden set

Golden-set JSONL format (one JSON object per line):
    {"question": "...", "relevant": ["wikipedia.org", "nature.com"]}
A retrieved chunk counts as relevant when its URL contains any fragment.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agent import MAX_CHARS_PER_PAGE, MAX_PAGES, _MemIndex  # noqa: E402
from app.ingest import chunk_document, fetch_document  # noqa: E402
from app.tools import web_search  # noqa: E402
from concurrent.futures import ThreadPoolExecutor, as_completed  # noqa: E402

SAMPLE_SET = [
    {
        "question": "How do CRISPR gene edits work?",
        "relevant": ["crispr", "gene", "dna", "cas9", "genome"],
    },
    {
        "question": "What causes inflation in an economy?",
        "relevant": ["inflation", "economy", "economics", "investopedia", "imf"],
    },
    {
        "question": "How does the James Webb Space Telescope work?",
        "relevant": ["webb", "jwst", "nasa", "telescope", "esa"],
    },
]

K_VALUES = (1, 3, 6)


def collect_chunks(question: str) -> list[dict]:
    """Run the search+fetch+chunk half of the pipeline (no LLM)."""
    urls: dict[str, str] = {}
    for r in web_search(question, max_results=10):
        url = r.get("url") or ""
        if url and url not in urls and len(urls) < MAX_PAGES:
            urls[url] = (r.get("title") or "").strip() or url

    pages = list(urls)[:MAX_PAGES]
    docs = []
    with ThreadPoolExecutor(max_workers=min(6, len(pages))) as pool:
        futures = {pool.submit(fetch_document, u): u for u in pages}
        for fut in as_completed(futures):
            try:
                docs.append(fut.result())
            except Exception:
                pass

    chunks = []
    for doc in docs:
        doc.text = doc.text[:MAX_CHARS_PER_PAGE]
        chunks.extend(chunk_document(doc))
    return chunks


def is_relevant(url: str, fragments: list[str]) -> bool:
    low = url.lower()
    return any(f.lower() in low for f in fragments)


def evaluate(cases: list[dict]) -> None:
    hits_at = {k: 0 for k in K_VALUES}
    rr_sum = 0.0
    n_evaluated = 0

    for case in cases:
        q = case["question"]
        rel = case["relevant"]
        print(f"\n=== {q}")
        t0 = time.monotonic()
        try:
            chunks = collect_chunks(q)
        except Exception as e:
            print(f"    pipeline failed: {e}")
            continue
        if not chunks:
            print("    no chunks retrieved")
            continue

        index = _MemIndex()
        index.add_many(
            [c["text"] for c in chunks],
            [{"url": c["url"], "title": c["title"]} for c in chunks],
        )
        top = index.search(q, top_k=max(K_VALUES))
        dt = time.monotonic() - t0

        n_evaluated += 1
        first_rel_rank = None
        for rank, hit in enumerate(top, 1):
            mark = is_relevant(hit["url"], rel)
            if mark and first_rel_rank is None:
                first_rel_rank = rank
            flag = "HIT " if mark else "    "
            print(f"    {flag}#{rank} score={hit['score']:.3f} {hit['url'][:80]}")
        print(f"    ({len(chunks)} chunks indexed, {dt:.1f}s)")

        for k in K_VALUES:
            if first_rel_rank is not None and first_rel_rank <= k:
                hits_at[k] += 1
        if first_rel_rank is not None:
            rr_sum += 1.0 / first_rel_rank

    if n_evaluated:
        print("\n==== Summary ====")
        for k in K_VALUES:
            print(f"Hit@{k}: {hits_at[k]}/{n_evaluated} = {hits_at[k] / n_evaluated:.0%}")
        print(f"MRR:   {rr_sum / n_evaluated:.3f}")


if __name__ == "__main__":
    cases = SAMPLE_SET
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
        cases = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    evaluate(cases)
