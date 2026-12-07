"""Policy service settings. Every value comes from the environment; nothing secret is hard-coded."""

import os


def _bool(name: str, default: str) -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes"}


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


class Settings:
    mock: bool = _bool("MOCK", "true")

    # Root folder for terms, clause store and the Chroma index (Docker: ./data mounted at /data).
    index_dir: str = os.getenv("POLICY_INDEX_DIR", "/data/policy_index")

    # Embeddings. Empty = BM25 only (stated in /health). Tested: intfloat/multilingual-e5-base.
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "")
    embedding_device: str = os.getenv("EMBEDDING_DEVICE", "cpu")

    # OCR. TESSERACT_CMD is only needed when tesseract is not on PATH (e.g. Windows).
    tesseract_cmd: str = os.getenv("TESSERACT_CMD", "")
    ocr_langs: str = os.getenv("OCR_LANGS", "ara+eng")
    ocr_dpi: int = int(os.getenv("OCR_DPI", "200"))
    # PDF text layer: auto = use it unless missing/broken/shaped Arabic; trust = always use it; ocr = always OCR
    pdf_text_layer: str = os.getenv("PDF_TEXT_LAYER", "auto")
    max_upload_mb: float = _float("POLICY_MAX_UPLOAD_MB", 25)

    # LLM (optional). No key = extractive answers that quote the clause.
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_model: str = os.getenv("LLM_MODEL", "") or "claude-opus-5-5"
    llm_effort: str = os.getenv("LLM_EFFORT", "medium")

    # Evidence thresholds for answering (not yet calibrated on real documents; see README).
    min_term_coverage: float = _float("POLICY_MIN_TERM_COVERAGE", 0.34)
    min_semantic_score: float = _float("POLICY_MIN_SEMANTIC_SCORE", 0.77)


settings = Settings()
