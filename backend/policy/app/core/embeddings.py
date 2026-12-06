"""Multilingual sentence embeddings (Arabic + English).

EMBEDDING_MODEL selects the model (Hugging Face id or local path). Tested: intfloat/multilingual-e5-base.
Also supported (not tested here): BAAI/bge-m3. Empty EMBEDDING_MODEL = no semantic retrieval (BM25 only).
If a model is configured but cannot be loaded, EmbeddingUnavailable is raised: there is no silent fallback.
"""

import logging
import threading
from typing import Protocol

from app.config import settings

log = logging.getLogger(__name__)


class EmbeddingUnavailable(RuntimeError):
    pass


class Embedder(Protocol):
    name: str

    def embed_passages(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class SentenceTransformerEmbedder:
    """Wraps sentence-transformers. e5 models need 'query: ' / 'passage: ' prefixes; vectors are L2-normalised."""

    def __init__(self, name: str, device: str = "cpu"):
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as e:
            raise EmbeddingUnavailable(
                "sentence-transformers is not installed (pip install -r requirements-ml.txt)."
            ) from e
        try:
            self.model = SentenceTransformer(name, device=device)
        except Exception as e:  # noqa: BLE001 - download / load errors come in many types
            raise EmbeddingUnavailable(f"Could not load embedding model '{name}': {type(e).__name__}: {e}") from e
        self.name = name
        self._e5 = "e5" in name.lower()

    def _encode(self, texts: list[str]) -> list[list[float]]:
        vecs = self.model.encode(texts, batch_size=16, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
        return vecs.tolist()

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        return self._encode([f"passage: {t}" if self._e5 else t for t in texts])

    def embed_query(self, text: str) -> list[float]:
        return self._encode([f"query: {text}" if self._e5 else text])[0]


_lock = threading.Lock()
_cache: dict[str, Embedder] = {}
_override: Embedder | None = None


def set_embedder(embedder: Embedder | None) -> None:
    """Tests only: use a given embedder instead of EMBEDDING_MODEL."""
    global _override
    _override = embedder


def semantic_enabled() -> bool:
    return _override is not None or bool(settings.embedding_model)


def ready() -> bool:
    """The configured model is loaded (the first load downloads it if it is not cached)."""
    return _override is not None or settings.embedding_model in _cache


def get_embedder() -> Embedder:
    if _override is not None:
        return _override
    name = settings.embedding_model
    if not name:
        raise EmbeddingUnavailable("EMBEDDING_MODEL is not set.")
    with _lock:
        if name not in _cache:
            log.info("loading embedding model %s", name)
            _cache[name] = SentenceTransformerEmbedder(name, settings.embedding_device)
        return _cache[name]
