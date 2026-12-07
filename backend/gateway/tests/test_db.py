"""Database layer on an in-memory SQLite database (PostgreSQL in Docker uses the same code)."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from ajeer_contracts.common import Car, CarCategory, CarStatus, InsuranceType
from ajeer_contracts.decision import CarOffer, CarSearchResponse
from ajeer_contracts.gateway import BookingRequest, PaymentStatus, RentalStatus, ReturnRequest, Role
from ajeer_contracts.policy import PolicyTerms
from app import clients, db, main
from app.clients import ServiceError
from app.lifecycle import InvalidTransition
from app.models import PaymentRow

RIYADH = timezone(timedelta(hours=3))
DAY = datetime(2026, 12, 10, 10, 0, tzinfo=RIYADH)
RENTER = "U-002"  # seeded example renter
CAMRY = "CAR-0007"  # seeded, CO-01, 180 SAR/day
COMPREHENSIVE = InsuranceType.comprehensive


@pytest.fixture(autouse=True)
def fresh_db():
    db.configure("sqlite://")
    db.seed_demo()
    db.set_car_status(CAMRY, CarStatus.available)  # the fixture shows it rented
    yield


def book(car_id=CAMRY, start=DAY, days=3, hours=0, renter=RENTER):
    req = BookingRequest(car_id=car_id, start_at=start, end_at=start + timedelta(days=days, hours=hours))
    return db.create_rental(renter, req, COMPREHENSIVE)


def new_car(plate="TST 0001", **kw) -> Car:
    return Car(car_id="", company_id="ignored", make="Kia", model="K5", year=2025, plate=plate,
               category=CarCategory.sedan, seats=5, daily_rate_sar=150, **kw)


def test_seed_is_idempotent():
    db.seed_demo()
    companies = db.list_companies()
    assert [c.company_id for c in companies] == ["CO-01", "CO-02", "CO-03", "CO-04", "CO-05"]
    assert all(c.name.startswith("[مثال]") for c in companies)  # no real office name without its permission
    assert all(c.company_id == "CO-01" for c in db.company_cars("CO-01"))
    assert len(db.company_cars("CO-04")) == 2 and len(db.company_cars("CO-05")) == 2


def test_add_car_gets_a_free_id_and_company_from_path():
    car = db.add_car("CO-02", new_car())
    assert car.company_id == "CO-02" and car.car_id.startswith("CAR-")
    assert car.car_id not in {c.car_id for c in db.company_cars("CO-01")}
    with pytest.raises(db.Conflict):
        db.add_car("CO-02", new_car())  # same plate
    with pytest.raises(db.NotFound):
        db.add_car("CO-99", new_car("TST 0002"))


def test_total_counts_started_days():
    assert book(days=3).total_sar == 540
    assert book(start=DAY + timedelta(days=10), days=3, hours=2).total_sar == 720  # 3 days and 2 hours -> 4 days


def test_rental_keeps_dates_with_timezone():
    r = db.get_rental(book().rental_id)
    assert r.start_at == DAY and r.start_at.tzinfo is not None
    assert r.rental_id.startswith("R-2026-")
    assert r.company_name.startswith("[مثال]") and r.renter_name and r.plate
    assert r.status is RentalStatus.requested and r.insurance_type is COMPREHENSIVE


def test_overlapping_booking_is_refused_until_rejected():
    first = book()
    with pytest.raises(db.Conflict) as e:
        book(start=DAY + timedelta(days=1))
    assert e.value.code == "car_unavailable"
    book(start=DAY + timedelta(days=3))  # starts when the first ends: allowed
    db.reject_rental(first.rental_id)
    book(start=DAY + timedelta(hours=1), days=1)  # rejected frees the dates


def test_booking_checks():
    with pytest.raises(db.Conflict):
        book(days=0)
    db.set_car_status(CAMRY, CarStatus.maintenance)
    with pytest.raises(db.Conflict):
        book()
    with pytest.raises(db.Conflict):
        book(car_id="CAR-0011", renter="U-101")  # office accounts cannot book
    with pytest.raises(db.NotFound):
        book(car_id="CAR-9999")


def test_status_flow_with_tajeer_and_car_status():
    r = book()
    with pytest.raises(InvalidTransition):
        db.set_rental_status(r.rental_id, RentalStatus.active)  # the office must accept first
    r = db.accept_rental(r.rental_id)
    assert r.status is RentalStatus.contracted and r.tajeer_contract_no.startswith("TJ-MOCK-")
    with pytest.raises(InvalidTransition):
        db.save_return_readings(r.rental_id, ReturnRequest(odometer_km=1000, fuel_eighths=8))
    r = db.set_rental_status(r.rental_id, RentalStatus.active)
    assert db.get_car(CAMRY).status is CarStatus.rented
    r = db.save_return_readings(r.rental_id, ReturnRequest(odometer_km=12345, fuel_eighths=6))
    assert (r.status, r.odometer_km, r.fuel_eighths) == (RentalStatus.active, 12345, 6)


def test_reject_refunds_the_booking_payment():
    r = book()
    with db.session() as s:
        s.add(PaymentRow(payment_id="PAY-T1", rental_id=r.rental_id, purpose="booking", amount_sar=Decimal(540),
                         status="paid", provider_ref="PAY-MOCK-1", created_at=DAY))
    assert db.reject_rental(r.rental_id).status is RentalStatus.rejected
    with db.session() as s:
        assert s.get(PaymentRow, "PAY-T1").status == PaymentStatus.refunded.value
    with pytest.raises(InvalidTransition):
        db.accept_rental(r.rental_id)


def test_search_inputs():
    db.set_car_status("CAR-0011", CarStatus.maintenance)
    book()
    book(start=DAY + timedelta(days=20))  # outside the window
    cars, bookings = db.search_inputs(DAY + timedelta(days=1), DAY + timedelta(days=2), "الرياض")
    ids = {c.car_id for c in cars}
    assert CAMRY in ids and "CAR-0011" not in ids
    assert [(b.car_id, b.start_at) for b in bookings] == [(CAMRY, DAY)]
    assert db.search_inputs(DAY, DAY + timedelta(days=1), "جدة") == ([], [])


def test_dashboard():
    request = book(start=DAY + timedelta(days=5))
    pickup = db.accept_rental(book(car_id="CAR-0011", start=DAY.replace(hour=18)).rental_id)
    d = db.dashboard("CO-01", DAY)
    assert [r.rental_id for r in d.requests] == [request.rental_id]
    assert [r.rental_id for r in d.pickups_today] == [pickup.rental_id]
    assert d.date == DAY.replace(hour=0) and d.returns_today == [] and d.awaiting_review == []
    assert sum(d.fleet.model_dump().values()) == len(db.company_cars("CO-01"))


def test_users():
    u = db.create_user(Role.renter, "[مثال] سارة", "0555555555")
    assert u.user_id not in ("U-002", "U-101") and db.get_user(u.user_id).name == "[مثال] سارة"
    with pytest.raises(db.Conflict):
        db.create_user(Role.renter, "x", "0555555555")
    assert db.create_user(Role.office, "x", "0555555555").role == "office"  # same phone, other portal
    assert db.user_by_phone("0555555555", Role.renter).user_id == u.user_id


# ---------- API in real mode (no Docker: SQLite and a fake policy service) ----------

@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr(main.settings, "mock", False)
    monkeypatch.setattr(main, "policy_terms", lambda cid: PolicyTerms(company_id=cid, insurance_type="third_party"))
    return TestClient(main.app)  # no lifespan: the test database is already set up


def login(api, phone, role="renter", password="ajeer123"):
    r = api.post("/auth/login", json={"phone": phone, "password": password, "role": role})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_api_booking_and_errors(api):
    renter, office = login(api, "0500000002"), login(api, "0500000101", "office")
    body = {"car_id": CAMRY, "start_at": DAY.isoformat(), "end_at": (DAY + timedelta(days=2)).isoformat()}
    assert api.post("/rentals", json=body).json()["detail"]["code"] == "not_logged_in"
    assert api.post("/rentals", json=body, headers=office).json()["detail"]["code"] == "wrong_role"
    r = api.post("/rentals", json=body, headers=renter)
    assert r.status_code == 200 and r.json()["insurance_type"] == "third_party" and r.json()["total_sar"] == 360
    assert r.json()["renter_id"] == RENTER
    rid = r.json()["rental_id"]
    assert api.post("/rentals", json=body, headers=renter).json()["detail"]["code"] == "car_unavailable"
    assert api.post(f"/rentals/{rid}/pickup/acknowledge", json={"odometer_km": 41200, "fuel_eighths": 8}, headers=renter).status_code == 409
    assert api.post(f"/rentals/{rid}/accept", headers=renter).status_code == 403  # only the office accepts
    assert api.post(f"/rentals/{rid}/accept", headers=office).json()["status"] == "contracted"
    miss = api.get("/rentals/R-0000-0000", headers=renter)
    assert miss.status_code == 404 and miss.json()["detail"]["code"] == "rental_not_found"
    assert [x["rental_id"] for x in api.get("/companies/CO-01/rentals?status=contracted", headers=office).json()["rentals"]] == [rid]
    assert [x["rental_id"] for x in api.get("/me/rentals", headers=renter).json()["rentals"]] == [rid]


def test_api_offices_see_only_their_own(api):
    renter, office = login(api, "0500000002"), login(api, "0500000101", "office")
    other_office = login(api, "0500000104", "office")  # CO-04
    rid = book().rental_id
    assert api.get(f"/rentals/{rid}", headers=renter).status_code == 200
    assert api.get(f"/rentals/{rid}", headers=office).status_code == 200
    assert api.get(f"/rentals/{rid}", headers=other_office).json()["detail"]["code"] == "not_your_rental"
    assert api.post(f"/rentals/{rid}/accept", headers=other_office).json()["detail"]["code"] == "other_office"
    assert api.get("/companies/CO-01/dashboard", headers=other_office).status_code == 403
    u = api.post("/auth/signup", json={"role": "renter", "name": "[مثال] سارة", "phone": "0555555555", "password": "secret1"})
    stranger = {"Authorization": f"Bearer {u.json()['token']}"}
    assert api.get(f"/rentals/{rid}", headers=stranger).status_code == 403
    assert api.post("/payments", json={"rental_id": rid, "purpose": "booking"}, headers=stranger).status_code == 403
    assert api.post("/payments", json={"rental_id": rid, "purpose": "booking"}, headers=renter).json()["status"] == "paid"


def test_api_signup_and_login(api):
    r = api.post("/auth/signup", json={"role": "office", "name": "[مثال] نورة", "phone": "+966 55 123 4567",
                                       "password": "secret1", "company_name": "[مثال] مكتب جديد", "city": "جدة"})
    assert r.status_code == 200, r.text
    me = r.json()
    assert me["role"] == "office" and me["company_id"] and me["token"]
    assert any(c.company_id == me["company_id"] and c.name == "[مثال] مكتب جديد" for c in db.list_companies())
    assert db.get_user(me["user_id"]).phone == "0551234567" and db.get_user(me["user_id"]).password_hash != "secret1"
    assert login(api, "٠٥٥١٢٣٤٥٦٧", "office", "secret1")  # Arabic digits work
    bad = api.post("/auth/login", json={"phone": "0551234567", "password": "wrong!", "role": "office"})
    assert bad.status_code == 401 and bad.json()["detail"]["code"] == "invalid_login"
    other_portal = api.post("/auth/login", json={"phone": "0551234567", "password": "secret1", "role": "renter"})
    assert other_portal.status_code == 401  # an office account does not open the renter portal
    again = api.post("/auth/signup", json={"role": "office", "name": "x", "phone": "0551234567", "password": "secret1",
                                           "company_name": "y", "city": "جدة"})
    assert again.json()["detail"]["code"] == "phone_taken"
    short = api.post("/auth/signup", json={"role": "renter", "name": "x", "phone": "0551234567", "password": "123"})
    assert short.status_code == 422
    no_office = api.post("/auth/signup", json={"role": "office", "name": "x", "phone": "0559999999", "password": "secret1"})
    assert no_office.json()["detail"]["code"] == "office_details_missing"
    assert api.get("/me/rentals", headers={"Authorization": "Bearer nonsense"}).json()["detail"]["code"] == "invalid_token"


def test_api_search_skips_offices_without_policy_and_names_offices(api, monkeypatch):
    def terms(cid):
        if cid == "CO-02":
            raise ServiceError("policy", 404, "policy_not_found", "no policy")
        return PolicyTerms(company_id=cid, insurance_type="comprehensive", deductible_sar=2000)

    def fake_decision(req):  # decision /search answers with ids in company_name; skips cars without terms
        offers = [CarOffer(car=c, company_name=c.company_id, days=1, total_sar=c.daily_rate_sar,
                           insurance_type=req.terms[c.company_id].insurance_type) for c in req.cars if c.company_id in req.terms]
        return CarSearchResponse(offers=offers)

    # The search lives in app.search (shared with the agent's search_cars tool): patch the clients it calls.
    monkeypatch.setattr(clients, "policy_terms", terms)
    monkeypatch.setattr(clients, "decision_search", fake_decision)
    r = api.get("/cars/search", params={"start_at": DAY.isoformat(), "end_at": (DAY + timedelta(days=1)).isoformat()})
    assert r.status_code == 200
    offices = {(o["car"]["company_id"], o["company_name"]) for o in r.json()["offers"]}
    assert offices and all(cid != "CO-02" and name.startswith("[مثال]") for cid, name in offices)


def test_api_office_without_policy_cannot_take_bookings(api, monkeypatch):
    def no_policy(cid):
        raise ServiceError("policy", 404, "policy_not_found", "no policy")

    monkeypatch.setattr(main, "policy_terms", no_policy)
    body = {"car_id": CAMRY, "start_at": DAY.isoformat(), "end_at": (DAY + timedelta(days=1)).isoformat()}
    r = api.post("/rentals", json=body, headers=login(api, "0500000002"))
    assert r.status_code == 409 and r.json()["detail"]["code"] == "policy_missing"
