"""Runs in mock mode: checks that every route answers in the contract's shape."""

from fastapi.testclient import TestClient

from ajeer_contracts.gateway import ChatResponse, LoginResponse, PhotoRecord, Rental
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


def test_chat():
    r = client.post("/chat", json={"rental_id": "R-2026-0412", "message": "Can I extend?"})
    assert r.status_code == 200
    ChatResponse.model_validate(r.json())
