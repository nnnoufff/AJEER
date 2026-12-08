"""Runs in mock mode: checks that every route answers in the contract's shape."""

from fastapi.testclient import TestClient

from ajeer_contracts.decision import CarSearchResponse
from ajeer_contracts.gateway import (
    CarsResponse,
    ChatResponse,
    CompaniesResponse,
    LoginResponse,
    OfficeDashboard,
    Payment,
    PhotoRecord,
    Rental,
    RentalsResponse,
    ReturnReport,
)
from ajeer_contracts.mock import load_fixture
from app.main import app

client = TestClient(app)
RID, REPORT = "R-2026-0412", "RR-2026-0091"


def test_signup_and_login_by_role():
    r = client.post("/auth/signup", json={"role": "office", "name": "مكتب تجربة", "phone": "0500000001", "password": "ajeer123", "company_name": "مكتب تجربة", "city": "الرياض"})
    assert LoginResponse.model_validate(r.json()).company_id
    renter = LoginResponse.model_validate(client.post("/auth/login", json={"phone": "0500000000", "password": "ajeer123"}).json())
    office = LoginResponse.model_validate(client.post("/auth/login", json={"phone": "0500000001", "password": "ajeer123", "role": "office"}).json())
    assert (renter.role.value, office.role.value) == ("renter", "office")


def test_companies_and_fleet():
    CompaniesResponse.model_validate(client.get("/companies").json())
    CarsResponse.model_validate(client.get("/companies/CO-01/cars").json())
    car = load_fixture("gateway/cars.json")["cars"][1]
    assert client.post("/companies/CO-01/cars", json=car).status_code == 200
    assert client.post(f"/cars/{car['car_id']}/status", json={"status": "maintenance"}).json()["status"] == "maintenance"


def test_search():
    r = client.get("/cars/search", params={"start_at": "2026-12-12T10:00:00+03:00", "end_at": "2026-12-15T10:00:00+03:00", "max_daily_rate_sar": 200})
    assert r.status_code == 200
    CarSearchResponse.model_validate(r.json())


def test_booking_flow():
    body = {"car_id": "CAR-0102", "start_at": "2026-12-12T10:00:00+03:00", "end_at": "2026-12-15T10:00:00+03:00"}
    assert client.post("/rentals", json=body).json()["status"] == "requested"
    assert Payment.model_validate(client.post("/payments", json={"rental_id": RID, "purpose": "booking"}).json()).status.value == "paid"
    assert client.post(f"/rentals/{RID}/accept").json()["status"] == "contracted"
    assert client.post(f"/rentals/{RID}/reject").json()["status"] == "rejected"
    assert client.post("/payments/PAY-0001/refund").json()["status"] == "refunded"
    assert client.post(f"/rentals/{RID}/pickup/acknowledge", json={"odometer_km": 41200, "fuel_eighths": 8}).json()["status"] == "active"
    Rental.model_validate(client.get(f"/rentals/{RID}").json())


def test_rental_lists_and_dashboard():
    RentalsResponse.model_validate(client.get("/me/rentals").json())
    requested = client.get("/companies/CO-01/rentals", params={"status": "requested"}).json()["rentals"]
    assert requested and all(r["status"] == "requested" for r in requested)
    OfficeDashboard.model_validate(client.get("/companies/CO-01/dashboard").json())


def test_photo():
    r = client.post(
        f"/rentals/{RID}/photos",
        data={"stage": "return", "view": "rear_left", "taken_at": "2026-11-15T17:42:00+03:00", "lat": 24.7, "lng": 46.6, "device_id": "DEV-01"},
        files={"photo": ("a.jpg", b"x", "image/jpeg")},
    )
    assert r.status_code == 200
    PhotoRecord.model_validate(r.json())


def test_return_flow():
    assert client.post(f"/rentals/{RID}/return", json={"odometer_km": 18240, "fuel_eighths": 6}).json()["odometer_km"] == 18240
    report = ReturnReport.model_validate(client.post(f"/rentals/{RID}/receive").json())
    assert report.status.value == "awaiting_office_review"
    ReturnReport.model_validate(client.get(f"/rentals/{RID}/report").json())
    assert client.post(f"/reports/{REPORT}/damages/d-003/review", json={"confirmed": False}).status_code == 200
    assert client.post(f"/reports/{REPORT}/approve").json()["status"] == "awaiting_renter"
    assert client.post(f"/reports/{REPORT}/dispute", json={"reason": "الخدش كان موجود"}).json()["status"] == "disputed"
    paid = client.post("/payments", json={"rental_id": RID, "purpose": "return_report"}).json()
    assert paid["amount_sar"] == report.renter_total_sar


def test_chat_search_without_company():
    r = ChatResponse.model_validate(client.post("/chat", json={"message": "أبي سيارة بـ 200 باليوم من 12 لين 15 ديسمبر"}).json())
    assert r.offers and r.booking_draft


def test_chat_during_rental():
    r = ChatResponse.model_validate(client.post("/chat", json={"company_id": "CO-01", "rental_id": RID, "message": "لو صار خدش وش علي؟"}).json())
    assert r.clauses and not r.booking_draft


def test_chat_needs_message():
    assert client.post("/chat", json={}).status_code == 422
