"""Runs in mock mode: checks that every route answers in the contract's shape."""

from fastapi.testclient import TestClient

from ajeer_contracts.decision import CarSearchResponse, DecideResponse, FeeResponse
from ajeer_contracts.mock import load_fixture
from app.main import app

client = TestClient(app)
DAMAGE = load_fixture("vision/compare.json")["damages"][0]
TERMS = load_fixture("policy/terms/CO-01.json")


def test_decide():
    r = client.post("/decide", json={"rental_id": "R-1", "damage": DAMAGE, "terms": TERMS, "repair_cost_sar": 3500})
    assert r.status_code == 200
    DecideResponse.model_validate(r.json())


def test_fees():
    r = client.post("/fees", json={"rental_id": "R-1", "terms": TERMS, "kind": "extend", "days": 2})
    assert r.status_code == 200
    FeeResponse.model_validate(r.json())


def test_search():
    cars = load_fixture("gateway/cars.json")["cars"]
    body = {
        "filters": {"start_at": "2026-12-12T10:00:00+03:00", "end_at": "2026-12-15T10:00:00+03:00", "max_daily_rate_sar": 200},
        "cars": cars,
        "bookings": [{"car_id": cars[0]["car_id"], "start_at": "2026-12-13T10:00:00+03:00", "end_at": "2026-12-14T10:00:00+03:00"}],
        "terms": {"CO-01": TERMS},
    }
    r = client.post("/search", json=body)
    assert r.status_code == 200
    CarSearchResponse.model_validate(r.json())
