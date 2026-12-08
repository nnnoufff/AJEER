"""Suggested deposit: class base, moved by the renter's reputation level, and who may ask for it."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from ajeer_contracts.common import CarCategory
from ajeer_contracts.gateway import ReputationLevel
from ajeer_contracts.policy import PolicyTerms
from app import db, deposit, main
from app.models import RentalRow, UserRow

T0 = datetime(2026, 6, 1, 10, 0, tzinfo=timezone.utc)
n = 0


@pytest.fixture(autouse=True)
def fresh_db():
    global n
    n = 0
    db.configure("sqlite://")
    db.seed_demo()
    yield


def rental(status="closed", late_min=0, company="CO-01", car="CAR-0007", renter="U-002"):
    global n
    n += 1
    rid = f"R-D{n:03d}"
    start, end = T0 + timedelta(days=10 * n), T0 + timedelta(days=10 * n + 2)
    done = status in ("returned", "closed")
    with db.session() as s:
        s.add(RentalRow(rental_id=rid, company_id=company, car_id=car, renter_id=renter, insurance_type="comprehensive",
                        start_at=start, end_at=end, total_sar=Decimal(360), status=status,
                        received_at=end + timedelta(minutes=late_min) if done else None, created_at=start))
    return rid


def amounts(category, level):
    s = deposit.suggest("R-1", "U-1", category, level)
    return s.suggested_sar


def test_a_trusted_renter_pays_less_and_one_who_needs_attention_more():
    for cat in CarCategory:
        assert amounts(cat, ReputationLevel.trusted) < amounts(cat, ReputationLevel.new) < amounts(cat, ReputationLevel.watch)


def test_a_new_renter_gets_the_class_base_unchanged():
    s = deposit.suggest("R-1", "U-1", CarCategory.suv, ReputationLevel.new)
    assert (s.base_sar, s.adjustment_pct, s.adjustment_sar, s.suggested_sar) == (3000, 0, 0, 3000)


def test_the_amounts_of_each_class_and_level():
    assert [amounts(CarCategory.suv, lv) for lv in (ReputationLevel.trusted, ReputationLevel.new, ReputationLevel.watch)] == [2100, 3000, 4500]
    assert [amounts(CarCategory.sedan, lv) for lv in (ReputationLevel.trusted, ReputationLevel.new, ReputationLevel.watch)] == [1050, 1500, 2250]


def test_the_adjustment_adds_up_to_the_suggestion_and_is_a_multiple_of_50():
    for cat in CarCategory:
        for lv in ReputationLevel:
            s = deposit.suggest("R-1", "U-1", cat, lv)
            assert s.base_sar + s.adjustment_sar == s.suggested_sar and s.suggested_sar % 50 == 0


def test_the_slider_range_holds_every_suggestion():
    for cat in CarCategory:
        for lv in ReputationLevel:
            s = deposit.suggest("R-1", "U-1", cat, lv)
            assert s.min_sar <= s.suggested_sar <= s.max_sar


def test_for_rental_reads_the_reputation_of_the_renter():
    rental(late_min=300)
    rental(late_min=300)  # two late returns of two: needs attention
    req = rental(status="requested", car="CAR-0011")  # an SUV
    s = deposit.for_rental(req)
    assert (s.level, s.suggested_sar, s.category) == (ReputationLevel.watch, 4500, CarCategory.suv)


def test_for_rental_of_a_renter_without_history_is_the_base():
    with db.session() as s:
        s.add(UserRow(user_id="U-099", role="renter", name="عميل جديد", phone="0500000099"))
    req = rental(status="requested", car="CAR-0011", renter="U-099")
    assert deposit.for_rental(req).level is ReputationLevel.new


# ---------- API ----------

@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr(main.settings, "mock", False)
    monkeypatch.setattr(main, "policy_terms", lambda cid: PolicyTerms(company_id=cid, insurance_type="third_party"))
    return TestClient(main.app)


def login(api, phone, role="renter"):
    r = api.post("/auth/login", json={"phone": phone, "password": "ajeer123", "role": role})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_api_the_office_gets_the_suggestion_for_its_booking(api):
    req = rental(status="requested", car="CAR-0011")
    r = api.get(f"/companies/CO-01/rentals/{req}/deposit", headers=login(api, "0500000101", "office"))
    assert r.status_code == 200 and r.json()["suggested_sar"] == 3000


def test_api_another_office_cannot_ask_about_it(api):
    req = rental(status="requested", car="CAR-0011")
    other = login(api, "0500000104", "office")  # CO-04
    assert api.get(f"/companies/CO-01/rentals/{req}/deposit", headers=other).status_code == 403
    assert api.get(f"/companies/CO-04/rentals/{req}/deposit", headers=other).status_code == 404  # not its booking


def test_api_renters_cannot_ask(api):
    req = rental(status="requested", car="CAR-0011")
    assert api.get(f"/companies/CO-01/rentals/{req}/deposit", headers=login(api, "0500000002")).status_code == 403


def test_mock_mode_returns_the_fixture(monkeypatch):
    monkeypatch.setattr(main.settings, "mock", True)
    r = TestClient(main.app).get("/companies/CO-01/rentals/R-1/deposit")
    assert r.status_code == 200 and r.json()["suggested_sar"] == 4500
