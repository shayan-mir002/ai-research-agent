from __future__ import annotations

import chromadb
from chromadb.config import Settings as ChromaSettings

from .config import settings
from .embeddings import get_embedder

COLLECTION = "research"


class VectorStore:
    def __init__(self) -> None:
        settings.ensure_dirs()
        client = chromadb.PersistentClient(
            path=str(settings.chroma_dir),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self.embedder = get_embedder()
        self.collection = client.get_or_create_collection(
            name=COLLECTION,
            metadata={"hnsw:space": "cosine"},
        )

    def add_documents(self, chunks: list[dict[str, str]]) -> int:
        if not chunks:
            return 0
        ids = [f"{c['doc_id']}-{c['chunk_index']}" for c in chunks]
        existing = set(self.collection.get(ids=ids)["ids"])
        new_chunks = [c for c, i in zip(chunks, ids) if i not in existing]
        new_ids = [i for i in ids if i not in existing]
        if not new_chunks:
            return 0
        embeddings = self.embedder.embed([c["text"] for c in new_chunks])
        self.collection.add(
            ids=new_ids,
            documents=[c["text"] for c in new_chunks],
            metadatas=[
                {"url": c["url"], "title": c["title"], "doc_id": c["doc_id"]}
                for c in new_chunks
            ],
            embeddings=embeddings,
        )
        return len(new_chunks)

    def search(self, query: str, *, top_k: int | None = None) -> list[dict]:
        k = top_k or settings.top_k
        embedding = self.embedder.embed_one(query)
        res = self.collection.query(
            query_embeddings=[embedding],
            n_results=k,
            include=["documents", "metadatas", "distances"],
        )
        docs = res["documents"][0]
        metas = res["metadatas"][0]
        dists = res["distances"][0]
        return [
            {
                "text": d,
                "url": m.get("url", ""),
                "title": m.get("title", ""),
                "score": 1.0 - float(s),
            }
            for d, m, s in zip(docs, metas, dists)
        ]

    def count(self) -> int:
        return self.collection.count()

    def sources(self) -> list[dict]:
        res = self.collection.get(include=["metadatas"])
        seen: dict[str, dict] = {}
        for meta in res["metadatas"]:
            url = meta.get("url", "")
            if url and url not in seen:
                seen[url] = {"url": url, "title": meta.get("title", ""), "chunks": 0}
            if url in seen:
                seen[url]["chunks"] += 1
        return list(seen.values())


_store: VectorStore | None = None


def get_store() -> VectorStore:
    global _store
    if _store is None:
        _store = VectorStore()
    return _store
