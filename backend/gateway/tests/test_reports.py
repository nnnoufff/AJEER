"""Photos, return report, review, approval, dispute and payments on SQLite.
Vision, policy and decision are replaced by small fakes that follow their contracts."""

import os
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from ajeer_contracts.common import CarStatus, Clause, InsuranceType, View
from ajeer_contracts.decision import DecideResponse, FeeKind, FeeResponse, Payer
from ajeer_contracts.gateway import (
    BookingRequest,
    PaymentPurpose,
    PaymentRequest,
    PaymentStatus,
    PhotoStage,
    PhotoStatus,
    PickupRequest,
    RentalStatus,
    ReturnRequest,
)
from ajeer_contracts.policy import PolicyTerms
from ajeer_contracts.vision import CompareResponse, Damage, InspectResponse
from app import db, main, payments, reports, storage
from app.clients import ServiceError
from app.config import settings
from app.lifecycle import InvalidTransition

NOW = datetime.now(timezone.utc)
CAMRY = "CAR-0007"
JPEG = b"\xff\xd8\xff\xe0" + b"photo"
CLAUSE = Clause(ref="Policy §4.2", text="نسبة التحمل 2,000 ريال")


@pytest.fixture(autouse=True)
def setup(tmp_path, monkeypatch):
    db.configure("sqlite://")
    db.seed_demo()
    db.set_car_status(CAMRY, CarStatus.available)
    monkeypatch.setattr(settings, "photo_dir", str(tmp_path / "photos"))
    monkeypatch.setattr(reports, "policy_terms", lambda cid: PolicyTerms(
        company_id=cid, insurance_type="comprehensive", deductible_sar=2000, daily_rate_sar=180))
    monkeypatch.setattr(reports, "decision_decide", fake_decide)
    monkeypatch.setattr(reports, "decision_fees", fake_fees)
    monkeypatch.setattr(reports, "vision_compare", lambda req: CompareResponse(rental_id=req.rental_id, damages=DAMAGES))
    calls.clear()


calls: list = []


def fake_decide(req):
    """Comprehensive: the renter pays min(cost, deductible)."""
    calls.append(("decide", req.damage.damage_id, req.repair_cost_sar))
    cost = req.repair_cost_sar
    return DecideResponse(damage_id=req.damage.damage_id, payer=Payer.renter, rule_id="R4_comprehensive_deductible",
                          renter_cap_sar=2000, renter_amount_sar=None if cost is None else min(cost, 2000),
                          insurer_amount_sar=None if cost is None else max(0, cost - 2000), clause=CLAUSE)


def fake_fees(req):
    calls.append(("fees", req.kind.value, req.hours, req.fuel_eighths_missing))
    if req.kind is FeeKind.fuel:
        per = req.terms.fuel_fee_per_eighth_sar
        if per is None:  # like decision /fees: no price, no fee
            raise ServiceError("decision", 422, "http_422", "policy has no fuel_fee_per_eighth_sar")
        return FeeResponse(kind=req.kind, amount_sar=req.fuel_eighths_missing * per, breakdown=[f"{req.fuel_eighths_missing}/8"])
    if req.kind is FeeKind.early_return:  # like decision /fees: refund only when the policy allows it
        amount = -req.days * req.terms.daily_rate_sar if req.terms.early_return_refund else 0
        return FeeResponse(kind=req.kind, amount_sar=amount, breakdown=[f"{req.days} أيام"])
    return FeeResponse(kind=req.kind, amount_sar=req.hours * 15, breakdown=[f"{req.hours} ساعات"])


def dmg(i, view, is_new, conf=0.9):
    return Damage(damage_id=f"d-00{i}", view=view, part="rear_door_right", type="dent", severity="medium",
                  bbox=[0, 0, 10, 10], confidence=conf, is_new=is_new, photo_before="C:/x", photo_after="C:/y")


DAMAGES = [dmg(1, View.rear_right, True), dmg(2, View.left, False), dmg(3, View.front, True, conf=0.5)]


def upload(rid, stage, view=View.front, data=JPEG):
    return storage.lock_photo(rid, stage, view, data, NOW, 24.7, 46.6, "DEV-1")


def returned_rental(late_hours=0, fuel=6, pickup=True):
    """A rental that is active, with 8 pickup and 8 return photos and the readings sent."""
    end = NOW - timedelta(hours=late_hours, minutes=10 if late_hours else -60)
    r = db.create_rental("U-002", BookingRequest(car_id=CAMRY, start_at=end - timedelta(days=2), end_at=end), InsuranceType.comprehensive)
    db.accept_rental(r.rental_id)
    if pickup:
        for v in View:
            upload(r.rental_id, PhotoStage.pickup, v)
    db.set_rental_status(r.rental_id, RentalStatus.active)
    for v in View:
        upload(r.rental_id, PhotoStage.return_, v)
    db.save_return_readings(r.rental_id, ReturnRequest(odometer_km=12000, fuel_eighths=fuel))
    return r.rental_id


# ---------- photos ----------

def test_photo_is_hashed_stored_once_and_verified():
    rid = returned_rental()
    photos = storage.latest_photos(rid, PhotoStage.return_)
    p = photos[View.front]
    assert p.url.startswith(f"/data/photos/{rid}/return/front-PH-") and len(p.sha256) == 64
    assert storage.file_path(p.url).read_bytes() == JPEG
    assert storage.verify_photo(p.photo_id) is PhotoStatus.verified
    path = storage.file_path(p.url)
    os.chmod(path, 0o644)
    path.write_bytes(JPEG + b"edited")
    assert storage.verify_photo(p.photo_id) is PhotoStatus.tampered


def test_retake_keeps_both_files_and_uses_the_latest():
    r = db.create_rental("U-002", BookingRequest(car_id=CAMRY, start_at=NOW, end_at=NOW + timedelta(days=1)), InsuranceType.comprehensive)
    db.accept_rental(r.rental_id)
    first = upload(r.rental_id, PhotoStage.pickup)
    second = upload(r.rental_id, PhotoStage.pickup, data=JPEG + b"2")
    assert first.url != second.url and storage.file_path(first.url).exists()
    assert storage.latest_photos(r.rental_id, PhotoStage.pickup)[View.front].photo_id == second.photo_id


def test_photo_checks():
    r = db.create_rental("U-002", BookingRequest(car_id=CAMRY, start_at=NOW, end_at=NOW + timedelta(days=1)), InsuranceType.comprehensive)
    with pytest.raises(db.Conflict) as e:
        upload(r.rental_id, PhotoStage.pickup)  # still requested
    assert e.value.code == "wrong_stage"
    db.accept_rental(r.rental_id)
    with pytest.raises(db.Conflict) as e:
        upload(r.rental_id, PhotoStage.pickup, data=b"not an image")
    assert e.value.code == "bad_image"
    with pytest.raises(db.Conflict):
        upload(r.rental_id, PhotoStage.return_)  # not active yet
    with pytest.raises(ValueError):
        storage.file_path("/data/photos/../../secret.txt")


def test_return_photos_lock_after_the_return_is_sent():
    rid = returned_rental()
    with pytest.raises(db.Conflict) as e:
        upload(rid, PhotoStage.return_)
    assert e.value.code == "return_sent"


# ---------- the report ----------

def test_receive_builds_the_report():
    rid = returned_rental(late_hours=3, fuel=6)
    rep = reports.create_on_receive(rid, None)
    assert rep.status.value == "awaiting_office_review" and rep.report_id.startswith("RR-")
    by_id = {d.damage.damage_id: d for d in rep.damages}
    assert [by_id[k].status.value for k in ("d-001", "d-002", "d-003")] == ["new", "pre_existing", "needs_confirmation"]
    # the cap is known before the repair cost; the photos are urls the browser can load
    assert by_id["d-001"].decision.renter_cap_sar == 2000 and by_id["d-001"].decision.renter_amount_sar is None
    assert by_id["d-002"].decision is None and by_id["d-003"].decision is None
    assert by_id["d-001"].damage.photo_after.startswith(f"/data/photos/{rid}/return/rear_right-")
    assert by_id["d-001"].damage.photo_before.startswith(f"/data/photos/{rid}/pickup/rear_right-")
    # late 3h10m -> 4 hours; fuel 6/8 -> 2 eighths. The policy has no fuel price: today's petrol price x the tank
    late, fuel = rep.fees
    assert (late.kind, late.amount_sar) == (FeeKind.late_return, 60)
    # sedan, no tank given -> 60 L (estimate): 60 / 8 x 2.18 = 16.35 per eighth
    assert (fuel.kind, fuel.amount_sar, fuel.clause) == (FeeKind.fuel, 32.7, None)
    assert "بنزين 91" in fuel.breakdown[0] and "تقديري" in fuel.breakdown[0]
    assert rep.renter_total_sar == 92.7
    r = db.get_rental(rid)
    assert r.status is RentalStatus.returned and r.received_at is not None
    assert db.get_car(CAMRY).status is CarStatus.awaiting_review
    assert reports.get_for_rental(rid).report_id == rep.report_id
    with pytest.raises(InvalidTransition):
        reports.create_on_receive(rid, None)  # only once


def test_receive_needs_the_return_and_nothing_changes_when_vision_fails(monkeypatch):
    later = NOW + timedelta(days=10)
    r = db.create_rental("U-002", BookingRequest(car_id=CAMRY, start_at=later, end_at=later + timedelta(days=1)), InsuranceType.comprehensive)
    db.accept_rental(r.rental_id)
    db.set_rental_status(r.rental_id, RentalStatus.active)
    with pytest.raises(db.Conflict) as e:
        reports.create_on_receive(r.rental_id, None)
    assert e.value.code == "return_not_sent"

    rid = returned_rental()

    def down(req):
        raise ServiceError("vision", 0, "unreachable")

    monkeypatch.setattr(reports, "vision_compare", down)
    with pytest.raises(ServiceError):
        reports.create_on_receive(rid, None)
    assert db.get_rental(rid).status is RentalStatus.active
    with pytest.raises(db.NotFound):
        reports.get_for_rental(rid)


def test_review_approve_and_pay_closes_everything():
    rid = returned_rental(fuel=8)  # full tank back: only the damage is charged
    rep = reports.create_on_receive(rid, None)
    with pytest.raises(db.Conflict) as e:
        reports.review_damage(rep.report_id, "d-001", True, None, None)
    assert e.value.code == "repair_cost_missing"
    with pytest.raises(db.Conflict) as e:
        reports.approve(rep.report_id, None)  # d-001 has no cost, d-003 waits for confirmation
    assert e.value.code == "review_incomplete"
    with pytest.raises(InvalidTransition):
        reports.review_damage(rep.report_id, "d-002", True, 100, None)  # pre-existing: not reviewable

    rep = reports.review_damage(rep.report_id, "d-001", True, 3500, None)
    d1 = next(d for d in rep.damages if d.damage.damage_id == "d-001")
    assert d1.status.value == "confirmed" and d1.repair_cost_sar == 3500 and d1.decision.renter_amount_sar == 2000
    rep = reports.review_damage(rep.report_id, "d-003", False, None, None)
    assert rep.renter_total_sar == 2000
    with pytest.raises(db.Conflict):
        payments.pay(PaymentRequest(rental_id=rid, purpose=PaymentPurpose.return_report), None)  # not approved yet

    rep = reports.approve(rep.report_id, "U-101")
    assert rep.status.value == "awaiting_renter" and rep.approved_by == "U-101"
    with pytest.raises(InvalidTransition):
        reports.review_damage(rep.report_id, "d-001", True, 1, None)  # locked after approval
    assert db.get_car(CAMRY).status is CarStatus.available  # back with the office: bookable before the renter pays

    p = payments.pay(PaymentRequest(rental_id=rid, purpose=PaymentPurpose.return_report), None)
    assert p.status is PaymentStatus.paid and p.amount_sar == 2000
    assert reports.get_for_rental(rid).status.value == "closed"
    assert db.get_rental(rid).status is RentalStatus.closed
    assert db.get_car(CAMRY).status is CarStatus.available
    with pytest.raises(db.Conflict):
        payments.pay(PaymentRequest(rental_id=rid, purpose=PaymentPurpose.return_report), None)


def test_nothing_to_charge_closes_at_approval(monkeypatch):
    monkeypatch.setattr(reports, "vision_compare", lambda req: CompareResponse(rental_id=req.rental_id, damages=[]))
    rid = returned_rental(fuel=8)
    rep = reports.approve(reports.create_on_receive(rid, None).report_id, None)
    assert rep.status.value == "closed" and rep.renter_total_sar == 0
    assert db.get_rental(rid).status is RentalStatus.closed


def test_dispute():
    monkeypatch_free = returned_rental(fuel=8)
    rep = reports.create_on_receive(monkeypatch_free, None)
    rep = reports.review_damage(rep.report_id, "d-001", True, 800, None)
    rep = reports.review_damage(rep.report_id, "d-003", True, 400, None)
    with pytest.raises(InvalidTransition):
        reports.dispute(rep.report_id, None, "غير صحيح")  # only after the office approved
    rep = reports.approve(rep.report_id, None)
    assert rep.renter_total_sar == 1200
    with pytest.raises(db.Conflict):
        reports.dispute(rep.report_id, None, "  ")
    rep = reports.dispute(rep.report_id, None, "الخدش كان موجود")
    assert rep.status.value == "disputed" and rep.dispute_reason == "الخدش كان موجود"


def test_tampered_return_photo_is_never_charged():
    rid = returned_rental()
    p = storage.latest_photos(rid, PhotoStage.return_)[View.rear_right]
    path = storage.file_path(p.url)
    os.chmod(path, 0o644)
    path.write_bytes(JPEG + b"edited")
    rep = reports.create_on_receive(rid, None)
    d1 = next(d for d in rep.damages if d.damage.damage_id == "d-001")
    assert d1.photo_status is PhotoStatus.tampered and d1.decision is None
    with pytest.raises(db.Conflict) as e:
        reports.review_damage(rep.report_id, "d-001", True, 3500, None)
    assert e.value.code == "photo_tampered"


def test_tampered_or_missing_pickup_photo_is_not_compared():
    seen = {}

    def compare(req):
        seen.update(req.pickup_photos)
        return CompareResponse(rental_id=req.rental_id, damages=[])

    rid = returned_rental()
    p = storage.latest_photos(rid, PhotoStage.pickup)[View.rear]
    os.chmod(storage.file_path(p.url), 0o644)
    storage.file_path(p.url).write_bytes(b"\xff\xd8\xffother")
    reports.vision_compare = compare
    try:
        reports.create_on_receive(rid, None)
    finally:
        reports.vision_compare = lambda req: CompareResponse(rental_id=req.rental_id, damages=DAMAGES)
    assert View.rear not in seen and len(seen) == 7


def test_booking_payment_and_refund():
    r = db.create_rental("U-002", BookingRequest(car_id=CAMRY, start_at=NOW, end_at=NOW + timedelta(days=2)), InsuranceType.comprehensive)
    p = payments.pay(PaymentRequest(rental_id=r.rental_id, purpose=PaymentPurpose.booking), "U-002")
    assert p.status is PaymentStatus.paid and p.amount_sar == 360
    with pytest.raises(db.Conflict):
        payments.pay(PaymentRequest(rental_id=r.rental_id, purpose=PaymentPurpose.booking), "U-002")
    with pytest.raises(db.Conflict):
        payments.pay(PaymentRequest(rental_id=r.rental_id, purpose=PaymentPurpose.booking), "U-003")  # not their booking
    assert payments.refund(p.payment_id).status is PaymentStatus.refunded
    with pytest.raises(db.Conflict):
        payments.refund(p.payment_id)


# ---------- API ----------

def test_api_photo_upload_serving_and_report(monkeypatch):
    monkeypatch.setattr(main.settings, "mock", False)
    api = TestClient(main.app)
    r = db.create_rental("U-002", BookingRequest(car_id=CAMRY, start_at=NOW, end_at=NOW + timedelta(days=1)), InsuranceType.comprehensive)
    db.accept_rental(r.rental_id)
    token = api.post("/auth/login", json={"phone": "0500000002", "password": "ajeer123"}).json()["token"]
    me = {"Authorization": f"Bearer {token}"}
    form = {"stage": "pickup", "view": "front", "taken_at": NOW.isoformat(), "lat": "24.7", "lng": "46.6", "device_id": "DEV-1"}
    files = {"photo": ("front.jpg", JPEG, "image/jpeg")}
    assert api.post(f"/rentals/{r.rental_id}/photos", data=form, files=files).status_code == 401
    res = api.post(f"/rentals/{r.rental_id}/photos", data=form, files=files, headers=me)
    assert res.status_code == 200, res.text
    url = res.json()["url"]
    got = api.get(url)
    assert got.status_code == 200 and got.content == JPEG
    assert api.get("/data/photos/../../etc/passwd").status_code == 404
    assert api.get(f"/rentals/{r.rental_id}/report", headers=me).json()["detail"]["code"] == "report_not_found"
    bad = api.post(f"/rentals/{r.rental_id}/photos", data=form, files={"photo": ("x.jpg", b"text", "image/jpeg")}, headers=me)
    assert bad.status_code == 409 and bad.json()["detail"]["code"] == "bad_image"
    # Inspection goes through the gateway: only the stored, hash-checked photo is sent to vision.
    sent = []
    monkeypatch.setattr(main.clients, "vision_inspect", lambda rid, view, data: sent.append(data) or InspectResponse(
        rental_id=rid, view=view, damages=[dmg(1, View.front, False)]))
    ok = api.post(f"/rentals/{r.rental_id}/photos/pickup/front/inspect", headers=me)
    assert ok.status_code == 200 and ok.json()["damages"][0]["damage_id"] == "d-001" and sent == [JPEG]
    missing = api.post(f"/rentals/{r.rental_id}/photos/pickup/rear/inspect", headers=me)
    assert missing.status_code == 404 and missing.json()["detail"]["code"] == "photo_not_found"
    assert api.post(f"/rentals/{r.rental_id}/photos/pickup/front/inspect").status_code == 401


# ---------- pickup readings and cancellation ----------

def test_fuel_and_extra_km_are_measured_from_the_pickup_readings(monkeypatch):
    """Fuel is missing against the pickup reading (not a full tank); km over the daily limit are charged."""
    monkeypatch.setattr(reports, "policy_terms", lambda cid: PolicyTerms(
        company_id=cid, insurance_type="comprehensive", deductible_sar=2000, daily_rate_sar=180,
        km_limit_per_day=300, extra_km_fee_sar=0.5))
    end = NOW + timedelta(hours=1)
    r = db.create_rental("U-002", BookingRequest(car_id=CAMRY, start_at=end - timedelta(days=2), end_at=end), InsuranceType.comprehensive)
    db.accept_rental(r.rental_id)
    for v in View:
        upload(r.rental_id, PhotoStage.pickup, v)
    active = db.acknowledge_pickup(r.rental_id, PickupRequest(odometer_km=11000, fuel_eighths=5))
    assert active.status is RentalStatus.active and active.pickup_odometer_km == 11000 and active.pickup_fuel_eighths == 5
    for v in View:
        upload(r.rental_id, PhotoStage.return_, v)
    db.save_return_readings(r.rental_id, ReturnRequest(odometer_km=11700, fuel_eighths=4))  # 700 km, limit 600
    calls.clear()
    reports.create_on_receive(r.rental_id, office_user_id=None)
    fees = [c for c in calls if c[0] == "fees"]
    assert ("fees", "fuel", 0, 1) in fees  # 5/8 at pickup, 4/8 at return: one eighth, not four
    assert any(c[1] == "extra_km" for c in fees)


def test_renter_cancels_before_acceptance_and_is_refunded():
    r = db.create_rental("U-002", BookingRequest(car_id=CAMRY, start_at=NOW + timedelta(days=3), end_at=NOW + timedelta(days=5)), InsuranceType.comprehensive)
    p = payments.pay(PaymentRequest(rental_id=r.rental_id, purpose=PaymentPurpose.booking), "U-002")
    assert p.status is PaymentStatus.paid
    assert db.cancel_rental(r.rental_id).status is RentalStatus.cancelled
    assert db.car_available(CAMRY, r.start_at, r.end_at)  # the dates are free again
    with pytest.raises(InvalidTransition):
        db.cancel_rental(r.rental_id)
    r2 = db.create_rental("U-002", BookingRequest(car_id=CAMRY, start_at=r.start_at, end_at=r.end_at), InsuranceType.comprehensive)
    db.accept_rental(r2.rental_id)
    with pytest.raises(InvalidTransition):  # after the office accepted, cancelling goes through the office
        db.cancel_rental(r2.rental_id)
    from app.models import PaymentRow
    with db.session() as s:
        assert s.get(PaymentRow, p.payment_id).status == PaymentStatus.refunded.value


def test_office_terms_are_read_through_the_gateway(monkeypatch):
    monkeypatch.setattr(main.settings, "mock", False)
    monkeypatch.setattr(main, "policy_terms", lambda cid: PolicyTerms(company_id=cid, insurance_type="comprehensive", deductible_sar=2000))
    r = TestClient(main.app).get("/companies/CO-01/terms")
    assert r.status_code == 200 and r.json()["deductible_sar"] == 2000


def test_photo_db_copy_restores_a_file_the_disk_lost(monkeypatch):
    """PHOTO_DB_COPY (Hugging Face Space: the disk is wiped on restart, the database is not)."""
    monkeypatch.setattr(settings, "photo_db_copy", True)
    rid = returned_rental()
    p = storage.latest_photos(rid, PhotoStage.return_)[View.rear_right]
    path = storage.file_path(p.url)
    os.chmod(path, 0o644)
    path.unlink()
    assert storage.verify_photo(p.photo_id) is PhotoStatus.verified and path.read_bytes() == JPEG
    cover = storage.save_car_photo(CAMRY, JPEG)[0]
    os.chmod(storage.file_path(cover), 0o644)
    storage.file_path(cover).unlink()
    assert storage.local_file(cover).read_bytes() == JPEG


def test_without_db_copy_a_lost_photo_is_tampered():
    rid = returned_rental()
    p = storage.latest_photos(rid, PhotoStage.return_)[View.rear_right]
    os.chmod(storage.file_path(p.url), 0o644)
    storage.file_path(p.url).unlink()
    assert storage.verify_photo(p.photo_id) is PhotoStatus.tampered


# ---------- early return ----------

def early_rental(days_early: int, refund: bool, monkeypatch, damages=()):
    """A 4-day rental, paid, sent back `days_early` days (and a few hours) before its end."""
    monkeypatch.setattr(reports, "policy_terms", lambda cid: PolicyTerms(
        company_id=cid, insurance_type="comprehensive", deductible_sar=2000, daily_rate_sar=180,
        early_return_refund=refund))
    monkeypatch.setattr(reports, "vision_compare", lambda req: CompareResponse(rental_id=req.rental_id, damages=list(damages)))
    end = NOW + timedelta(days=days_early, hours=3)
    r = db.create_rental("U-002", BookingRequest(car_id=CAMRY, start_at=end - timedelta(days=4), end_at=end), InsuranceType.comprehensive)
    payments.pay(PaymentRequest(rental_id=r.rental_id, purpose=PaymentPurpose.booking), "U-002")
    db.accept_rental(r.rental_id)
    for v in View:
        upload(r.rental_id, PhotoStage.pickup, v)
    db.set_rental_status(r.rental_id, RentalStatus.active)
    for v in View:
        upload(r.rental_id, PhotoStage.return_, v)
    db.save_return_readings(r.rental_id, ReturnRequest(odometer_km=12000, fuel_eighths=8))
    return r.rental_id


def test_early_return_shows_on_the_office_dashboard(monkeypatch):
    rid = early_rental(2, False, monkeypatch)
    day = db.dashboard(db.get_rental(rid).company_id, NOW)
    assert rid in [r.rental_id for r in day.returns_today]


def test_early_return_without_refund_closes_with_a_zero_line(monkeypatch):
    rid = early_rental(2, False, monkeypatch)
    rep = reports.create_on_receive(rid, None)
    early = [f for f in rep.fees if f.kind is FeeKind.early_return]
    assert len(early) == 1 and early[0].amount_sar == 0 and ("fees", "early_return", 0, 0) in calls
    rep = reports.approve(rep.report_id, "U-101")
    assert rep.status.value == "closed" and db.get_rental(rid).status is RentalStatus.closed


def test_early_return_refund_is_paid_back_at_approval(monkeypatch):
    rid = early_rental(2, True, monkeypatch)  # 2 whole unused days x 180
    rep = reports.create_on_receive(rid, None)
    assert rep.renter_total_sar == -360
    rep = reports.approve(rep.report_id, "U-101")
    assert rep.status.value == "closed" and db.get_car(CAMRY).status is CarStatus.available
    income = db.company_income(db.get_rental(rid).company_id, NOW - timedelta(days=1))
    assert income["refunded_sar"] == 360 and income["bookings_paid_sar"] == 720


def test_early_return_refund_is_netted_against_a_damage(monkeypatch):
    rid = early_rental(2, True, monkeypatch, damages=[dmg(1, View.rear_right, True)])
    rep = reports.create_on_receive(rid, None)
    rep = reports.review_damage(rep.report_id, "d-001", True, 500, None)
    assert rep.renter_total_sar == 140  # 500 damage - 360 refund
    assert reports.approve(rep.report_id, "U-101").status.value == "awaiting_renter"


def test_less_than_a_day_early_is_not_an_early_return(monkeypatch):
    rid = early_rental(0, True, monkeypatch)
    rep = reports.create_on_receive(rid, None)
    assert not [f for f in rep.fees if f.kind is FeeKind.early_return]


# ---------- office terms: form > policy > TGA minimum ----------

def test_office_terms_form_wins_and_only_its_office_can_save_it(monkeypatch):
    from app import clients, terms
    monkeypatch.setattr(main.settings, "mock", False)
    monkeypatch.setattr(clients, "policy_terms", lambda cid: (_ for _ in ()).throw(
        ServiceError("policy", 404, "terms_not_found", "no terms")))
    t, source = terms.terms_with_source("CO-01")
    assert source == "tga" and t.insurance_type.value == "third_party" and t.deductible_sar is None
    assert t.clauses[0].ref.endswith("§35")

    api = TestClient(main.app)
    office = {"Authorization": "Bearer " + api.post("/auth/login", json={"phone": "0500000101", "password": "ajeer123", "role": "office"}).json()["token"]}
    body = {"insurance_type": "comprehensive", "deductible_sar": 1500, "min_driver_age": 23}
    assert api.put("/companies/CO-01/terms/form", json=body).status_code == 401
    assert api.put("/companies/CO-02/terms/form", json=body, headers=office).status_code == 403  # not its office
    assert api.put("/companies/CO-01/terms/form", json={"insurance_type": "comprehensive"}, headers=office).status_code == 409
    res = api.put("/companies/CO-01/terms/form", json=body, headers=office)
    assert res.status_code == 200, res.text
    got = res.json()
    assert got["insurance_type"] == "comprehensive" and got["deductible_sar"] == 1500 and got["min_driver_age"] == 23
    assert got["clauses"][0]["ref"] == terms.FORM_REF and "1,500" in got["clauses"][0]["text"]
    assert api.get("/companies/CO-01/terms/form", headers=office).json()["source"] == "office"

    # the report and its fees use the car's own daily rate, not an office-wide one
    car = db.get_car(CAMRY)
    assert terms.for_car(terms.office_terms("CO-01"), CAMRY).daily_rate_sar == float(car.daily_rate_sar)
