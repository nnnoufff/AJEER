"""Runs in mock mode: checks that every route answers in the contract's shape."""

from fastapi.testclient import TestClient

from ajeer_contracts.policy import PolicyTerms, SearchResponse, UploadPolicyResponse
from app.main import app

client = TestClient(app)


def test_upload():
    r = client.post("/policies", data={"company_id": "CO-01"}, files={"file": ("p.pdf", b"x", "application/pdf")})
    assert r.status_code == 200
    UploadPolicyResponse.model_validate(r.json())


def test_terms_per_office():
    for company_id in ("CO-01", "CO-02", "CO-03"):
        r = client.get(f"/terms/{company_id}")
        assert r.status_code == 200
        assert PolicyTerms.model_validate(r.json()).company_id == company_id


def test_search():
    r = client.post("/search", json={"company_id": "CO-01", "question": "Can I extend?"})
    assert r.status_code == 200
    SearchResponse.model_validate(r.json())
