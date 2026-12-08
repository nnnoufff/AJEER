"""Renter reputation: the four signals, the three levels, and who may look it up."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from ajeer_contracts.gateway import RentalStatus, ReputationLevel
from ajeer_contracts.policy import PolicyTerms
from app import db, main, reputation
from app.models import RentalRow, ReportDamageRow, ReturnReportRow

T0 = datetime(2026, 6, 1, 10, 0, tzinfo=timezone.utc)
RENTER = "U-002"
n = 0


@pytest.fixture(autouse=True)
def fresh_db():
    global n
    n = 0
    db.configure("sqlite://")
    db.seed_demo()
    yield


def rental(status="closed", late_min=0, fees=(), damage=None, report_status="closed", company="CO-01", renter=RENTER):
    """One finished rental, with its report when it has fees or a damage. late_min: minutes after end_at."""
    global n
    n += 1
    rid = f"R-T{n:03d}"
    start, end = T0 + timedelta(days=10 * n), T0 + timedelta(days=10 * n + 2)
    with db.session() as s:
        s.add(RentalRow(rental_id=rid, company_id=company, car_id="CAR-0007", renter_id=renter, insurance_type="comprehensive",
                        start_at=start, end_at=end, total_sar=Decimal(360), status=status,
                        received_at=end + timedelta(minutes=late_min) if status in ("returned", "closed") else None,
                        created_at=start))
        if fees or damage:
            s.add(ReturnReportRow(report_id=f"RP-T{n:03d}", rental_id=rid, status=report_status, renter_total_sar=0,
                                  fees=[{"kind": k, "amount_sar": a, "breakdown": []} for k, a in fees]))
            if damage:
                s.add(ReportDamageRow(report_id=f"RP-T{n:03d}", damage_id="d-001", damage={}, status=damage))
    return rid


def rep(renter=RENTER):
    return reputation.renter_reputation(renter)


def test_no_history_is_new():
    r = rep()
    assert (r.level, r.completed_rentals) == (ReputationLevel.new, 0)


def test_little_history_is_new_even_with_a_problem():
    rental(late_min=300)
    r = rep()
    assert r.level is ReputationLevel.new and r.late_returns == 1  # one rental is not enough to judge


def test_clean_history_is_trusted():
    for _ in range(3):
        rental()
    r = rep()
    assert r.level is ReputationLevel.trusted and r.completed_rentals == 3
    assert (r.late_returns, r.damaged_rentals, r.fee_rentals, r.cancellations) == (0, 0, 0, 0)


def test_grace_period_is_not_late():
    rental(late_min=60)
    rental(late_min=61)
    assert rep().late_returns == 1


def test_signals_are_counted_per_rental():
    rental(late_min=300, fees=[("late_return", 90)])  # late and a fee: one problem rental, counted in both signals
    rental(damage="confirmed")
    rental(fees=[("extend", 100), ("early_return", 0)])  # normal use: not a fee problem
    rental(damage="pre_existing")  # not the renter's
    rental(damage="rejected")
    r = rep()
    assert (r.late_returns, r.fee_rentals, r.damaged_rentals, r.completed_rentals) == (1, 1, 1, 5)


def test_a_draft_report_does_not_count_for_damages():
    rental(damage="confirmed", report_status="awaiting_office_review")
    rental()
    assert rep().damaged_rentals == 0


def test_unfinished_rentals_do_not_count():
    rental(status="requested")
    rental(status="active")
    rental(status="rejected")
    assert rep().completed_rentals == 0


def test_repeated_problems_need_attention():
    rental(late_min=300)
    rental(damage="confirmed")
    rental()
    rental()
    rental()
    r = rep()  # 2 of 5 = 40%
    assert r.level is ReputationLevel.watch


def test_one_problem_in_many_is_still_trusted():
    rental(late_min=300)
    for _ in range(3):
        rental()
    assert rep().level is ReputationLevel.trusted


def test_level_rules():
    L = reputation.level
    assert L(1, 1, 0) is ReputationLevel.new
    assert L(5, 1, 0) is ReputationLevel.trusted
    assert L(5, 2, 0) is ReputationLevel.watch
    assert L(10, 2, 0) is ReputationLevel.trusted  # 20%
    assert L(4, 0, 3) is ReputationLevel.watch  # cancellations
    assert L(4, 0, 2) is ReputationLevel.trusted


def test_other_renters_are_not_mixed():
    rental(late_min=300)
    rental(late_min=300)
    rental(renter="U-001")
    assert rep().completed_rentals == 2 and rep("U-001").completed_rentals == 1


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


def test_api_office_sees_a_renter_who_booked_with_it(api):
    rental(company="CO-01")
    rental(company="CO-02", late_min=300)  # another company's rental still counts, without naming it
    r = api.get(f"/companies/CO-01/renters/{RENTER}/reputation", headers=login(api, "0500000101", "office"))
    assert r.status_code == 200
    body = r.json()
    assert body["completed_rentals"] == 2 and body["late_returns"] == 1
    assert "company" not in str(body).lower()


def test_api_only_for_renters_who_booked_with_the_office(api):
    rental(company="CO-01")
    other = login(api, "0500000104", "office")  # CO-04
    assert api.get(f"/companies/CO-04/renters/{RENTER}/reputation", headers=other).status_code == 404
    assert api.get(f"/companies/CO-01/renters/{RENTER}/reputation", headers=other).status_code == 403  # not its company


def test_api_renters_cannot_look_up(api):
    rental()
    r = api.get(f"/companies/CO-01/renters/{RENTER}/reputation", headers=login(api, "0500000002"))
    assert r.status_code == 403


def test_mock_mode_returns_the_fixture(monkeypatch):
    monkeypatch.setattr(main.settings, "mock", True)
    r = TestClient(main.app).get("/companies/CO-01/renters/U-002/reputation")
    assert r.status_code == 200 and r.json()["level"] == "trusted"
