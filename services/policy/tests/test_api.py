"""Runs in mock mode: checks that every route answers in the contract's shape."""

from fastapi.testclient import TestClient

from ajeer_contracts.policy import PolicyTerms, SearchResponse, UploadPolicyResponse
from app.main import app

client = TestClient(app)


def test_upload():
    r = client.post("/policies", data={"office_id": "OFF-07"}, files={"file": ("p.pdf", b"x", "application/pdf")})
    assert r.status_code == 200
    UploadPolicyResponse.model_validate(r.json())


def test_terms():
    r = client.get("/terms/OFF-07")
    assert r.status_code == 200
    PolicyTerms.model_validate(r.json())


def test_search():
    r = client.post("/search", json={"office_id": "OFF-07", "question": "Can I extend?"})
    assert r.status_code == 200
    SearchResponse.model_validate(r.json())
