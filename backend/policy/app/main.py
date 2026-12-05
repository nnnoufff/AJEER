"""Policy service — Member 2. Routes are ready; implement the functions in app/core/."""

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from ajeer_contracts.mock import load_fixture
from ajeer_contracts.policy import PolicyTerms, SearchRequest, SearchResponse, UploadPolicyResponse

from app.config import settings
from app.core import extract, ocr, rag

app = FastAPI(title="AJEER Policy")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
def health():
    return {"service": "policy", "mock": settings.mock}


@app.post("/policies", response_model=UploadPolicyResponse)
async def upload_policy(company_id: str = Form(...), file: UploadFile = File(...)):
    if settings.mock:
        return load_fixture("policy/upload.json")
    text = ocr.extract_text(await file.read(), file.filename)
    terms = extract.extract_terms(company_id, text)
    policy_id = rag.index_policy(company_id, text)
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
    return extract.load_terms(company_id)


@app.post("/search", response_model=SearchResponse)
def search(req: SearchRequest):
    if settings.mock:
        return load_fixture("policy/search.json")
    return rag.answer(req.company_id, req.question, req.top_k)
