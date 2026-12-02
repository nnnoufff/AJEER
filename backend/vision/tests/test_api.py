"""Runs in mock mode: checks that every route answers in the contract's shape."""

from fastapi.testclient import TestClient

from ajeer_contracts.vision import CompareResponse, InspectResponse
from app.main import app

client = TestClient(app)


def test_inspect():
    r = client.post("/inspect", data={"rental_id": "R-1", "view": "rear_left"}, files={"photo": ("a.jpg", b"x", "image/jpeg")})
    assert r.status_code == 200
    InspectResponse.model_validate(r.json())


def test_compare():
    r = client.post("/compare", json={"rental_id": "R-1", "pickup_photos": {}, "return_photos": {}})
    assert r.status_code == 200
    CompareResponse.model_validate(r.json())
