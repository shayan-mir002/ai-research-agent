from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    base_url: str = os.getenv("LLM_BASE_URL", "https://api.bluesminds.com/v1")
    api_key: str = os.getenv("LLM_API_KEY", "")
    model: str = os.getenv("LLM_MODEL", "meta/llama-3.1-8b-instruct")

    embeddings_provider: str = os.getenv("EMBEDDINGS_PROVIDER", "api")
    embeddings_model: str = os.getenv("EMBEDDINGS_MODEL", "nvidia/nv-embed-v1")
    local_embedding_model: str = os.getenv(
        "LOCAL_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
    )

    top_k: int = int(os.getenv("TOP_K", "6"))
    chunk_size: int = int(os.getenv("CHUNK_SIZE", "400"))
    chunk_overlap: int = int(os.getenv("CHUNK_OVERLAP", "50"))

    # Minimum seconds between LLM calls to stay under the gateway's rate cap.
    llm_min_interval: float = float(os.getenv("LLM_MIN_INTERVAL", "12"))

    data_dir: Path = Path(os.getenv("DATA_DIR", ".data"))

    @property
    def chroma_dir(self) -> Path:
        return self.data_dir / "chroma"

    @property
    def crawls_dir(self) -> Path:
        return self.data_dir / "crawls"

    def ensure_dirs(self) -> None:
        self.chroma_dir.mkdir(parents=True, exist_ok=True)
        self.crawls_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()
