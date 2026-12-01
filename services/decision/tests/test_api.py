"""Runs in mock mode: checks that every route answers in the contract's shape."""

from fastapi.testclient import TestClient

from ajeer_contracts.decision import DecideResponse, EstimateResponse, FeeResponse
from ajeer_contracts.mock import load_fixture
from app.main import app

client = TestClient(app)
DAMAGE = load_fixture("vision/compare.json")["damages"][0]
TERMS = load_fixture("policy/terms.json")


def test_decide():
    r = client.post("/decide", json={"rental_id": "R-1", "damage": DAMAGE, "terms": TERMS, "fault": "renter"})
    assert r.status_code == 200
    DecideResponse.model_validate(r.json())


def test_estimate():
    r = client.post("/estimate", json={"damage": DAMAGE})
    assert r.status_code == 200
    EstimateResponse.model_validate(r.json())


def test_fees():
    r = client.post("/fees", json={"rental_id": "R-1", "terms": TERMS, "kind": "extend", "days": 2})
    assert r.status_code == 200
    FeeResponse.model_validate(r.json())
