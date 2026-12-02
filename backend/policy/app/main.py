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
async def upload_policy(office_id: str = Form(...), file: UploadFile = File(...)):
    if settings.mock:
        return load_fixture("policy/upload.json")
    text = ocr.extract_text(await file.read(), file.filename)
    terms = extract.extract_terms(office_id, text)
    policy_id = rag.index_policy(office_id, text)
    extract.save_terms(terms)
    return UploadPolicyResponse(policy_id=policy_id, office_id=office_id, terms=terms)


@app.get("/terms/{office_id}", response_model=PolicyTerms)
def get_terms(office_id: str):
    if settings.mock:
        return load_fixture("policy/terms.json")
    return extract.load_terms(office_id)


@app.post("/search", response_model=SearchResponse)
def search(req: SearchRequest):
    if settings.mock:
        return load_fixture("policy/search.json")
    return rag.answer(req.office_id, req.question, req.top_k)
