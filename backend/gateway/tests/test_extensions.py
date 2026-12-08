"""Booking actions: extension requests (TGA 4801 Art. 34), office cancel before pickup, the licence check before booking
(Art. 47) and office car photos. SQLite and fakes, no network."""

from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from ajeer_contracts.common import CarStatus, InsuranceType
from ajeer_contracts.decision import FeeResponse
from ajeer_contracts.gateway import (
    BookingRequest,
    ExtensionStatus,
    PaymentPurpose,
    PaymentRequest,
    PaymentStatus,
    RentalStatus,
    Role,
)
from ajeer_contracts.policy import PolicyTerms
from app import clients, db, extensions, main, payments
from app.lifecycle import InvalidTransition
from app.models import PaymentRow
from tests.test_reports import JPEG, setup  # noqa: F401 — setup is the autouse fixture (SQLite, photo dir)

CAR = "CAR-0011"
NOW = datetime.now(timezone.utc)


@pytest.fixture(autouse=True)
def fakes(setup, monkeypatch):  # noqa: F811 — after the database is set up
    monkeypatch.setattr(clients, "policy_terms", lambda cid: PolicyTerms(
        company_id=cid, insurance_type="comprehensive", daily_rate_sar=180, extension_notice_hours=24))
    monkeypatch.setattr(clients, "decision_fees", lambda req: FeeResponse(
        kind=req.kind, amount_sar=req.days * 180, breakdown=[f"{req.days} × 180"]))
    db.set_car_status(CAR, CarStatus.available)


def booked(start_in=timedelta(days=1), days=3, status=RentalStatus.active):
    start = NOW + start_in
    r = db.create_rental("U-002", BookingRequest(car_id=CAR, start_at=start, end_at=start + timedelta(days=days)),
                         InsuranceType.comprehensive)
    payments.pay(PaymentRequest(rental_id=r.rental_id, purpose=PaymentPurpose.booking), "U-002")
    if status is not RentalStatus.requested:
        db.accept_rental(r.rental_id)
    if status is RentalStatus.active:
        db.set_rental_status(r.rental_id, RentalStatus.active)
    return db.get_rental(r.rental_id)


def payments_of(rental_id):
    with db.session() as s:
        return {(p.purpose, p.status) for p in s.query(PaymentRow).filter_by(rental_id=rental_id)}


# ---------- extensions ----------

def test_extension_is_paid_then_approved_and_moves_the_booking():
    r = booked()
    ext = extensions.request(r.rental_id, "U-002", 2)
    assert ext.status is ExtensionStatus.pending and ext.amount_sar == 360 and ext.new_end_at == r.end_at + timedelta(days=2)
    assert ("extension", "paid") in payments_of(r.rental_id)
    assert db.get_rental(r.rental_id).end_at == r.end_at  # nothing moves before the office approves
    with pytest.raises(db.Conflict) as e:
        extensions.request(r.rental_id, "U-002", 1)
    assert e.value.code == "extension_pending"
    extensions.approve(ext.extension_id, "U-001")
    after = db.get_rental(r.rental_id)
    assert after.end_at == ext.new_end_at and after.total_sar == r.total_sar + 360
    with pytest.raises(db.Conflict):
        extensions.reject(ext.extension_id, "U-001")  # already answered


def test_rejected_or_withdrawn_extension_is_refunded():
    r = booked()
    ext = extensions.reject(extensions.request(r.rental_id, "U-002", 1).extension_id, "U-001")
    assert ext.status is ExtensionStatus.rejected and ("extension", "refunded") in payments_of(r.rental_id)
    ext = extensions.cancel(extensions.request(r.rental_id, "U-002", 1).extension_id, "U-002")
    assert ext.status is ExtensionStatus.cancelled
    assert db.get_rental(r.rental_id).end_at == r.end_at


def test_extension_needs_the_car_free_and_the_office_notice():
    r = booked()
    db.create_rental("U-002", BookingRequest(car_id=CAR, start_at=r.end_at + timedelta(days=1),
                                             end_at=r.end_at + timedelta(days=3)), InsuranceType.comprehensive)
    with pytest.raises(db.Conflict) as e:
        extensions.request(r.rental_id, "U-002", 2)
    assert e.value.code == "car_unavailable"
    with pytest.raises(db.Conflict) as e:  # 24 hours' notice: 2 hours before the end is too late
        extensions.request(r.rental_id, "U-002", 1, now=r.end_at - timedelta(hours=2))
    assert e.value.code == "too_late_to_extend"
    with pytest.raises(db.Conflict) as e:
        extensions.request(r.rental_id, "U-009", 1)
    assert e.value.code == "not_your_rental"


def test_requested_booking_cannot_be_extended():
    with pytest.raises(db.Conflict) as e:
        extensions.request(booked(status=RentalStatus.requested).rental_id, "U-002", 1)
    assert e.value.code == "not_extendable"


def test_office_sees_pending_extensions_on_its_dashboard():
    r = booked()
    ext = extensions.request(r.rental_id, "U-002", 1)
    dash = db.dashboard(r.company_id, NOW)
    assert [x.extension_id for x in dash.extensions] == [ext.extension_id]


# ---------- cancellations ----------

def test_office_cancels_an_accepted_booking_with_a_refund():
    r = booked(status=RentalStatus.contracted)
    with pytest.raises(InvalidTransition):
        db.cancel_rental(r.rental_id)  # after acceptance the renter cannot cancel in the app
    out = db.office_cancel_rental(r.rental_id, "U-001", "السيارة في الصيانة")
    assert out.status is RentalStatus.cancelled and ("booking", "refunded") in payments_of(r.rental_id)


def test_office_cannot_cancel_after_pickup():
    with pytest.raises(InvalidTransition):
        db.office_cancel_rental(booked().rental_id, "U-001", "سبب")


# ---------- licence (TGA 4801 Art. 47) ----------

def _new_renter():
    return db.create_user(Role.renter, "[مثال] سارة", "0500000777").user_id


def test_booking_needs_a_valid_licence():
    uid = _new_renter()
    start = NOW + timedelta(days=2)
    req = BookingRequest(car_id=CAR, start_at=start, end_at=start + timedelta(days=2))
    with pytest.raises(db.Conflict) as e:
        db.create_rental(uid, req, InsuranceType.comprehensive)
    assert e.value.code == "licence_required"
    expired = req.model_copy(update={"licence_expiry": (start + timedelta(days=1)).date()})
    with pytest.raises(db.Conflict) as e:
        db.create_rental(uid, expired, InsuranceType.comprehensive)
    assert e.value.code == "licence_expired"
    ok = req.model_copy(update={"licence_expiry": date(2030, 1, 1)})
    db.create_rental(uid, ok, InsuranceType.comprehensive)
    assert db.renter_licence(uid) == date(2030, 1, 1)  # stored: the next booking does not ask again


# ---------- API ----------

def _login(c, phone, role):
    return {"Authorization": "Bearer " + c.post("/auth/login", json={"phone": phone, "password": "ajeer123",
                                                                     "role": role}).json()["token"]}


def test_api_extension_flow_and_car_photos(monkeypatch):
    monkeypatch.setattr(main.settings, "mock", False)
    c = TestClient(main.app)
    renter, office = _login(c, "0500000002", "renter"), _login(c, "0500000101", "office")
    r = booked()
    ext = c.post(f"/rentals/{r.rental_id}/extensions", json={"days": 2}, headers=renter)
    assert ext.status_code == 200, ext.text
    eid = ext.json()["extension_id"]
    assert c.post(f"/extensions/{eid}/approve", headers=renter).status_code == 403  # the office approves
    assert c.post(f"/extensions/{eid}/approve", headers=office).json()["status"] == "approved"
    assert len(c.get(f"/rentals/{r.rental_id}/extensions", headers=renter).json()["extensions"]) == 1
    assert c.get("/me/licence", headers=renter).json()["licence_expiry"] == "2029-12-31"

    car = c.post(f"/cars/{CAR}/photos", files={"photo": ("a.jpg", JPEG, "image/jpeg")}, headers=office)
    assert car.status_code == 200, car.text
    url = car.json()["photo_urls"][0]
    assert c.get(url).status_code == 200
    assert c.post(f"/cars/{CAR}/photos", files={"photo": ("a.jpg", JPEG, "image/jpeg")}, headers=renter).status_code == 403
    assert c.post(f"/cars/{CAR}/photos/remove", data={"url": url}, headers=office).json()["photo_urls"] == []

    c2 = booked(start_in=timedelta(days=10), status=RentalStatus.contracted)
    out = c.post(f"/rentals/{c2.rental_id}/office-cancel", json={"reason": "السيارة في الصيانة"}, headers=office)
    assert out.json()["status"] == "cancelled"


def test_month_income_counts_extensions_and_leaves_out_refunds():
    from app.agent import tools
    r = booked()
    extensions.approve(extensions.request(r.rental_id, "U-002", 2).extension_id, "U-001")
    gone = booked(start_in=timedelta(days=10), status=RentalStatus.contracted)
    db.office_cancel_rental(gone.rental_id, "U-001", "السيارة في الصيانة")
    inc = db.company_income("CO-01", tools.month_start())
    assert inc["extensions_paid_sar"] == 360 and inc["bookings_paid_sar"] == r.total_sar
    assert inc["total_paid_sar"] == r.total_sar + 360 and inc["refunded_sar"] == gone.total_sar
    assert tools.office_today("CO-01")["this_month_payments"] == inc  # the agent says the dashboard's figure


def test_api_photo_without_location_and_income_route(monkeypatch):
    monkeypatch.setattr(main.settings, "mock", False)
    c = TestClient(main.app)
    renter, office = _login(c, "0500000002", "renter"), _login(c, "0500000101", "office")
    r = booked(start_in=timedelta(minutes=-5), status=RentalStatus.contracted)  # pickup day is today
    form = {"stage": "pickup", "view": "front", "taken_at": NOW.isoformat(), "device_id": "DEV-1"}
    up = c.post(f"/rentals/{r.rental_id}/photos", data=form, files={"photo": ("a.jpg", JPEG, "image/jpeg")}, headers=renter)
    assert up.status_code == 200, up.text
    assert up.json()["lat"] is None and up.json()["sha256"]
    assert c.get("/companies/CO-01/income", headers=office).json()["total_paid_sar"] == r.total_sar
    assert c.get("/companies/CO-01/income", headers=renter).status_code == 403


def test_no_pickup_before_the_start_day():
    from ajeer_contracts.common import View
    from ajeer_contracts.gateway import PhotoStage, PickupRequest
    from app import storage
    r = booked(start_in=timedelta(days=3), status=RentalStatus.contracted)
    with pytest.raises(db.Conflict) as e:
        storage.lock_photo(r.rental_id, PhotoStage.pickup, View.front, JPEG, NOW, None, None, "DEV-1")
    assert e.value.code == "too_early_for_pickup"
    with pytest.raises(db.Conflict) as e:
        db.acknowledge_pickup(r.rental_id, PickupRequest(odometer_km=1000, fuel_eighths=8))
    assert e.value.code == "too_early_for_pickup"
    db.check_pickup_day(r.start_at, now=r.start_at)  # on the start day it opens
