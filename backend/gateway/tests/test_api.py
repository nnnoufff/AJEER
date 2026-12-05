"""Runs in mock mode: checks that every route answers in the contract's shape."""

from fastapi.testclient import TestClient

from ajeer_contracts.gateway import CarsResponse, ChatResponse, Claim, LoginResponse, PhotoRecord, Rental
from ajeer_contracts.mock import load_fixture
from app.main import app

client = TestClient(app)


def test_login():
    r = client.post("/auth/login", json={"phone": "0500000000", "otp": "0000"})
    assert r.status_code == 200
    LoginResponse.model_validate(r.json())


def test_rentals():
    r = client.post("/rentals", json=load_fixture("gateway/rental.json"))
    assert r.status_code == 200
    Rental.model_validate(client.get("/rentals/R-2026-0412").json())


def test_photo():
    r = client.post(
        "/rentals/R-2026-0412/photos",
        data={"stage": "pickup", "view": "rear_left", "taken_at": "2026-11-12T10:42:00+03:00", "lat": 24.7, "lng": 46.6, "device_id": "DEV-01"},
        files={"photo": ("a.jpg", b"x", "image/jpeg")},
    )
    assert r.status_code == 200
    PhotoRecord.model_validate(r.json())


def test_chat_during_rental():
    r = client.post("/chat", json={"company_id": "CO-01", "rental_id": "R-2026-0412", "message": "أبي أمدد يومين"})
    assert r.status_code == 200
    ChatResponse.model_validate(r.json())


def test_chat_before_booking():
    r = client.post("/chat", json={"company_id": "CO-01", "message": "كم نسبة التحمّل؟"})
    assert r.status_code == 200
    ChatResponse.model_validate(r.json())


def test_chat_needs_company():
    assert client.post("/chat", json={"message": "hi"}).status_code == 422


def test_cars():
    r = client.get("/cars", params={"company_id": "CO-01", "start_at": "2026-12-12T10:00:00+03:00", "end_at": "2026-12-15T10:00:00+03:00"})
    assert r.status_code == 200
    CarsResponse.model_validate(r.json())


def test_rental_lifecycle_routes():
    rid = "R-2026-0412"
    assert client.post(f"/rentals/{rid}/pickup/acknowledge").json()["status"] == "active"
    assert client.post(f"/rentals/{rid}/close").json()["status"] == "closed"


def test_claim_routes():
    rid, cid = "R-2026-0412", "C-2026-0091"
    Claim.model_validate(client.post(f"/rentals/{rid}/return").json())
    Claim.model_validate(client.get(f"/rentals/{rid}/claim").json())
    r = client.post(f"/claims/{cid}/damages/d-003/review", json={"confirmed": True})
    assert r.status_code == 200
    assert client.post(f"/claims/{cid}/approve").json()["status"] == "staff_approved"
    assert client.post(f"/claims/{cid}/accept").json()["status"] == "closed"
    assert client.post(f"/claims/{cid}/dispute").json()["status"] == "disputed"
