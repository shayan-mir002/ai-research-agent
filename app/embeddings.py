from __future__ import annotations

from .config import settings
from .llm import embed_api


class Embedder:
    """Wrapper around API-based or local embeddings."""

    def __init__(self) -> None:
        self._local = None
        self._dim: int | None = None

    def _load_local(self):
        if self._local is None:
            from sentence_transformers import SentenceTransformer

            self._local = SentenceTransformer(settings.local_embedding_model)
        return self._local

    def embed(self, texts: list[str]) -> list[list[float]]:
        if settings.embeddings_provider == "api":
            return embed_api(texts)
        model = self._load_local()
        return [v.tolist() for v in model.encode(texts)]

    def embed_one(self, text: str) -> list[float]:
        return self.embed([text])[0]

    @property
    def dimension(self) -> int:
        if self._dim is None:
            probe = self.embed(["dimension probe"])
            self._dim = len(probe[0])
        return self._dim


_embedder: Embedder | None = None


def get_embedder() -> Embedder:
    global _embedder
    if _embedder is None:
        _embedder = Embedder()
    return _embedder
