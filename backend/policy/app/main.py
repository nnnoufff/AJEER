"""Policy service — Member 2. Routes and models follow contracts/ajeer_contracts/policy.py.

Errors are JSON: {"detail": {"code": "...", "message": "..."}} with a stable code (see README.md).
"""

import logging
import threading

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from ajeer_contracts.mock import load_fixture
from ajeer_contracts.policy import PolicyTerms, SearchRequest, SearchResponse, UploadPolicyResponse

from app.config import settings
from app.core import embeddings, extract, llm, ocr, rag, store

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("policy")

app = FastAPI(title="AJEER Policy")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
def _warm_up():
    """Load the embedding model in the background so the first upload/search does not wait for it."""
    if settings.mock or not settings.embedding_model:
        return

    def load():
        try:
            embeddings.get_embedder()
            log.info("embedding model ready: %s", settings.embedding_model)
        except embeddings.EmbeddingUnavailable as e:
            log.error("embedding model unavailable: %s", e)

    threading.Thread(target=load, daemon=True).start()


def _err(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message})


def _company(company_id: str) -> str:
    try:
        return store.check_company_id(company_id)
    except store.InvalidCompanyId as e:
        raise _err(422, "invalid_company_id", str(e)) from e


@app.get("/health")
def health():
    info = {"service": "policy", "mock": settings.mock}
    if not settings.mock:
        info.update(
            retrieval="hybrid" if embeddings.semantic_enabled() else "bm25",
            embedding_model=settings.embedding_model or None,
            embedding_ready=embeddings.ready(),
            llm=llm.enabled(),
            ocr=ocr.ocr_status(),
        )
    return info


@app.post("/policies", response_model=UploadPolicyResponse)
async def upload_policy(company_id: str = Form(...), file: UploadFile = File(...)):
    if settings.mock:
        return load_fixture("policy/upload.json")
    company_id = _company(company_id)
    data = await file.read()
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise _err(413, "file_too_large", f"The file is larger than {settings.max_upload_mb:g} MB.")
    try:
        text = ocr.extract_text(data, file.filename or "")
        terms = extract.extract_terms(company_id, text)
        policy_id = rag.index_policy(company_id, text, doc_name=file.filename or "policy")
    except ocr.OCRError as e:
        status = 415 if e.code == "unsupported_file" else 503 if e.code in ("ocr_unavailable", "ocr_language_missing") else 422
        raise _err(status, e.code, e.message) from e
    except extract.InsuranceTypeUndetermined as e:
        raise _err(422, "insurance_type_not_found", str(e)) from e
    except embeddings.EmbeddingUnavailable as e:
        raise _err(503, "embeddings_unavailable", str(e)) from e
    extract.save_terms(terms)
    return UploadPolicyResponse(policy_id=policy_id, company_id=company_id, terms=terms)


@app.get("/terms/{company_id}", response_model=PolicyTerms)
def get_terms(company_id: str):
    if settings.mock:
        # One sample policy per office: contracts/fixtures/policy/terms/<company_id>.json (CO-01 when unknown).
        try:
            return load_fixture(f"policy/terms/{company_id}.json")
        except FileNotFoundError:
            return load_fixture("policy/terms/CO-01.json")
    try:
        return extract.load_terms(_company(company_id))
    except extract.TermsNotFound as e:
        raise _err(404, "terms_not_found", str(e)) from e


@app.post("/search", response_model=SearchResponse)
def search(req: SearchRequest):
    if settings.mock:
        return load_fixture("policy/search.json")
    if not req.question.strip():
        raise _err(422, "empty_question", "The question is empty.")
    try:
        return rag.answer(_company(req.company_id), req.question, req.top_k)
    except rag.PolicyNotFound as e:
        raise _err(404, "policy_not_found", str(e)) from e
    except embeddings.EmbeddingUnavailable as e:
        raise _err(503, "embeddings_unavailable", str(e)) from e
