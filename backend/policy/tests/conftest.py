"""Shared fixtures. Every test gets its own POLICY_INDEX_DIR; nothing is written to /data."""

import hashlib
import math
import re
import shutil
from pathlib import Path

import pytest

# Windows: probing Tesseract (PIL/pytesseract) before torch is loaded makes Chroma's native upsert crash later with an
# access violation. Import torch first whenever it is installed (a few seconds; nothing happens in the base CI install).
try:
    import sentence_transformers  # noqa: F401
except ImportError:
    pass

from app.config import settings
from app.core import embeddings, rag, vectors

SAMPLES = Path(__file__).parent / "samples"


def sample(name: str) -> str:
    return (SAMPLES / name).read_text(encoding="utf-8")


def tesseract_ready() -> bool:
    from app.core.ocr import ocr_status

    st = ocr_status()
    return bool(st.get("tesseract")) and not st.get("missing")


def real_embedding_model() -> str | None:
    """The configured model if it can be loaded (cached locally), else None -> real-embedding tests skip."""
    name = settings.embedding_model or "intfloat/multilingual-e5-base"
    from importlib.util import find_spec

    if not (find_spec("sentence_transformers") and find_spec("chromadb") and find_spec("huggingface_hub")):
        return None
    from huggingface_hub import try_to_load_from_cache

    if not isinstance(try_to_load_from_cache(name, "config.json"), str) and not Path(name).exists():
        return None
    return name


class HashingEmbedder:
    """TEST ONLY — not a real embedding model. Bag of hashed words, so unit tests of fusion and isolation run
    without downloading a model. Real-model tests are in test_real.py."""

    name = "test-hashing-embedder"

    def _vec(self, text: str) -> list[float]:
        v = [0.0] * 64
        for w in re.findall(r"\w+", text.lower()):
            v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 64] += 1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def embed_passages(self, texts):
        return [self._vec(t) for t in texts]

    def embed_query(self, text):
        return self._vec(text)


@pytest.fixture
def index_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "index_dir", str(tmp_path / "policy_index"))
    monkeypatch.setattr(settings, "embedding_model", "")
    monkeypatch.setattr(settings, "llm_api_key", "")
    rag._corpora.clear()
    rag._synced.clear()
    vectors.reset_client()
    embeddings.set_embedder(None)
    yield tmp_path / "policy_index"
    embeddings.set_embedder(None)
    vectors.reset_client()
    rag._corpora.clear()
    rag._synced.clear()
    shutil.rmtree(tmp_path / "policy_index", ignore_errors=True)


@pytest.fixture
def real_mode(index_dir, monkeypatch):
    monkeypatch.setattr(settings, "mock", False)
    return index_dir
