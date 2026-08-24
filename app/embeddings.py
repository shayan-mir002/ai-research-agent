from __future__ import annotations

import hashlib
import math
import re

import numpy as np

from .config import settings
from .llm import embed_api


class _HashingEmbedder:
    """Dependency-free lexical embedder (feature hashing + sublinear TF).

    Used as an automatic fallback when the local sentence-transformers model
    cannot load (e.g. torch not installed). Vectors are deterministic, L2-normalised,
    and live in a fixed space, so chunk and query embeddings stay comparable.
    """

    dim = 1024

    def _vec(self, text: str) -> list[float]:
        words = re.findall(r"[a-z0-9]+", (text or "").lower())
        grams = words + [f"{a}_{b}" for a, b in zip(words, words[1:])]
        v = np.zeros(self.dim, dtype=np.float32)
        if not grams:
            v[0] = 1.0
            return v.tolist()
        weight = 1.0 + math.log(len(grams))
        for g in grams:
            h = int.from_bytes(hashlib.md5(g.encode("utf-8")).digest(), "little")
            idx = h % self.dim
            sign = 1.0 if (h >> 64) & 1 else -1.0
            v[idx] += sign * weight
        n = float(np.linalg.norm(v))
        return (v / n).tolist() if n > 0 else v.tolist()

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_one(self, text: str) -> list[float]:
        return self._vec(text)

    @property
    def dimension(self) -> int:
        return self.dim


class Embedder:
    """Embeddings via the API gateway, local sentence-transformers, or the
    built-in hashing fallback (in that order of preference)."""

    def __init__(self) -> None:
        self._local = None
        self._fallback: _HashingEmbedder | None = None
        self._dim: int | None = None

    def _load_local(self):
        if self._local is None:
            from sentence_transformers import SentenceTransformer

            self._local = SentenceTransformer(settings.local_embedding_model)
        return self._local

    def embed(self, texts: list[str]) -> list[list[float]]:
        if settings.embeddings_provider == "api":
            return embed_api(texts)
        if self._fallback is None:
            try:
                model = self._load_local()
            except Exception:  # torch missing/broken -> dependency-free fallback
                self._fallback = _HashingEmbedder()
            else:
                return [v.tolist() for v in model.encode(texts)]
        return self._fallback.embed(texts)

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
