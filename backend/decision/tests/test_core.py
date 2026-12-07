"""Unit tests for the decision logic (rules, fees, search). Plain code: no mock mode involved."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from ajeer_contracts.common import Car, Clause
from ajeer_contracts.decision import Booking, CarSearchRequest, DecideRequest, FeeKind, FeeRequest, Payer, SearchFilters
from ajeer_contracts.mock import load_fixture
from ajeer_contracts.policy import PolicyTerms
from ajeer_contracts.vision import Damage

from app.core import fees, rules, search

T1 = PolicyTerms.model_validate(load_fixture("policy/terms/CO-01.json"))  # comprehensive, deductible 2,000
T2 = PolicyTerms.model_validate(load_fixture("policy/terms/CO-02.json"))  # comprehensive, deductible 1,500
T3 = PolicyTerms.model_validate(load_fixture("policy/terms/CO-03.json"))  # third party
NEW_DENT = Damage.model_validate(load_fixture("vision/compare.json")["damages"][0])  # dent, medium, is_new
OLD_SCRATCH = Damage.model_validate(load_fixture("vision/compare.json")["damages"][1])  # scratch, minor, not new


def dec(damage=NEW_DENT, terms=T1, cost=3500, driver_listed=True):
    return rules.decide(DecideRequest(rental_id="R-1", damage=damage, terms=terms, repair_cost_sar=cost, driver_listed=driver_listed))


# ---------- rules R1–R5 ----------

def test_r1_pre_existing_is_not_charged():
    r = dec(damage=OLD_SCRATCH)
    assert (r.rule_id, r.payer, r.renter_amount_sar) == (rules.R1, Payer.office, 0)


def test_r2_no_wear_by_default():
    # TGA documents define no wear exemption: a new minor scratch is chargeable unless the office rejects it.
    minor = NEW_DENT.model_copy(update={"type": "scratch", "severity": "minor", "is_new": True})
    assert dec(damage=minor).rule_id == rules.R4


def test_r2_normal_wear_is_not_charged(monkeypatch):
    monkeypatch.setattr(rules, "NORMAL_WEAR", {("scratch", "minor")})
    wear = NEW_DENT.model_copy(update={"type": "scratch", "severity": "minor", "is_new": True})
    r = dec(damage=wear)
    assert (r.rule_id, r.payer, r.renter_amount_sar) == (rules.R2, Payer.office, 0)


def test_r3_unlisted_driver_pays_full_cost_even_with_comprehensive():
    r = dec(driver_listed=False, cost=3500)
    assert r.rule_id == rules.R3 and r.payer == Payer.renter
    assert r.renter_cap_sar is None and r.renter_amount_sar == 3500 and r.insurer_amount_sar == 0


def test_r4_comprehensive_caps_at_deductible():
    r = dec(cost=3500)
    assert r.rule_id == rules.R4
    assert (r.renter_cap_sar, r.renter_amount_sar, r.insurer_amount_sar) == (2000, 2000, 1500)
    assert r.clause and r.clause.ref == "البند ٤.٢" and not r.needs_staff_review


def test_r4_cost_below_deductible_renter_pays_cost():
    r = dec(cost=900, terms=T2)
    assert (r.renter_amount_sar, r.insurer_amount_sar) == (900, 0)


def test_r4_without_repair_cost_returns_only_the_cap():
    r = dec(cost=None)
    assert r.renter_cap_sar == 2000 and r.renter_amount_sar is None and r.insurer_amount_sar is None


def test_r4_without_deductible_needs_staff():
    r = dec(terms=T1.model_copy(update={"deductible_sar": None}))
    assert r.rule_id == rules.R4 and r.needs_staff_review


def test_r5_third_party_full_cost():
    r = dec(terms=T3, cost=3500)
    assert r.rule_id == rules.R5 and r.renter_cap_sar is None and r.renter_amount_sar == 3500
    assert r.clause and r.clause.ref == "البند ٥.١"


def test_charge_without_clause_needs_staff():
    r = dec(terms=T3.model_copy(update={"clauses": []}))
    assert r.clause is None and r.needs_staff_review


def test_rule_order_pre_existing_beats_breach():
    assert dec(damage=OLD_SCRATCH, driver_listed=False).rule_id == rules.R1


# ---------- fees ----------

def fee(kind, terms=T1, **kw):
    return fees.calculate(FeeRequest(rental_id="R-1", terms=terms, kind=kind, **kw))


def test_extension_fee():
    r = fee(FeeKind.extend, days=2)
    assert r.amount_sar == 360 and r.clause.ref == "البند ٢.٣"
    assert r.breakdown == ["يومين × 180 ريال = 360 ريال"]


def test_late_fee_tga_formula_up_to_4_hours():
    # TGA regulation 4801, Art. 35: ((180 x 3) / 24) x 2 = 45
    r = fee(FeeKind.late_return, hours=3)
    assert r.amount_sar == 45 and r.clause.ref == "البند ٢.٥"
    assert fee(FeeKind.late_return, hours=4).amount_sar == 60


def test_late_fee_over_4_hours_is_one_day():
    assert fee(FeeKind.late_return, hours=5).amount_sar == 180
    assert fee(FeeKind.late_return, hours=24).amount_sar == 180


def test_late_fee_over_a_day():
    assert fee(FeeKind.late_return, hours=26).amount_sar == 180 + 30  # 1 day + (180 x 2 / 24) x 2
    assert fee(FeeKind.late_return, hours=30).amount_sar == 360


def test_late_fee_needs_daily_rate():
    with pytest.raises(fees.MissingTerm):
        fee(FeeKind.late_return, terms=T1.model_copy(update={"daily_rate_sar": None}), hours=2)


def test_no_lateness_is_zero():
    assert fee(FeeKind.late_return, hours=0).amount_sar == 0


def test_fuel_fee():
    r = fee(FeeKind.fuel, fuel_eighths_missing=2)
    assert r.amount_sar == 40 and r.clause.ref == "البند ٦.١"


def test_extra_km_fee():
    r = fee(FeeKind.extra_km, extra_km=110, days=3)
    assert r.amount_sar == 55 and r.breakdown[0].startswith("المسموح 300 كم")


def test_early_return_no_refund():
    assert fee(FeeKind.early_return, days=2).amount_sar == 0


def test_early_return_refund_is_negative():
    assert fee(FeeKind.early_return, terms=T1.model_copy(update={"early_return_refund": True}), days=2).amount_sar == -360


def test_missing_term_raises():
    with pytest.raises(fees.MissingTerm):
        fee(FeeKind.fuel, terms=T1.model_copy(update={"fuel_fee_per_eighth_sar": None}), fuel_eighths_missing=1)


def test_missing_term_is_422(monkeypatch):
    from app import main
    monkeypatch.setattr(main.settings, "mock", False)
    body = {"rental_id": "R-1", "terms": {**T1.model_dump(), "daily_rate_sar": None}, "kind": "extend", "days": 1}
    assert TestClient(main.app).post("/fees", json=body).status_code == 422


# ---------- search ----------

KSA = timezone(timedelta(hours=3))
START = datetime(2026, 12, 12, 10, tzinfo=KSA)
END = datetime(2026, 12, 15, 10, tzinfo=KSA)


def car(cid, company, cat, rate, status="available"):
    return Car(car_id=cid, company_id=company, make="X", model="Y", year=2024, plate=cid, category=cat, seats=5, daily_rate_sar=rate, status=status)


CARS = [
    car("A", "CO-01", "sedan", 180),
    car("B", "CO-02", "sedan", 160),
    car("C", "CO-03", "sedan", 120),
    car("D", "CO-01", "suv", 450),
    car("E", "CO-02", "family", 200),
    car("M", "CO-03", "sedan", 90, status="maintenance"),
]
TERMS = {"CO-01": T1, "CO-02": T2, "CO-03": T3}


def run(bookings=(), **filters):
    f = SearchFilters(start_at=START, end_at=END, **filters)
    return search.search(CarSearchRequest(filters=f, cars=CARS, bookings=list(bookings), terms=TERMS))


def test_rental_days():
    assert search.rental_days(START, END) == 3
    assert search.rental_days(START, START + timedelta(hours=2)) == 1
    assert search.rental_days(START, START + timedelta(days=2, hours=1)) == 3


def test_overlap_and_back_to_back():
    b = [Booking(car_id="A", start_at=END, end_at=END + timedelta(days=1))]
    assert search.is_available("A", b, START, END)  # starts exactly when ours ends
    b = [Booking(car_id="A", start_at=START + timedelta(days=1), end_at=START + timedelta(days=2))]
    assert not search.is_available("A", b, START, END)
    assert search.is_available("B", b, START, END)  # another car's booking


def test_cheapest_first_and_terms():
    r = run(category="sedan")
    assert [o.car.car_id for o in r.offers] == ["C", "B", "A"] and not r.alternatives
    a = r.offers[-1]
    assert (a.total_sar, a.insurance_type.value, a.deductible_sar) == (540, "comprehensive", 2000)


def test_maintenance_and_booked_cars_excluded():
    b = [Booking(car_id="C", start_at=START, end_at=END)]
    ids = [o.car.car_id for o in run(bookings=b).offers]
    assert "M" not in ids and "C" not in ids


def test_budget():
    assert [o.car.car_id for o in run(max_daily_rate_sar=170).offers] == ["C", "B"]


def test_alternatives_same_category_over_budget_first():
    r = run(category="suv", max_daily_rate_sar=200)
    assert r.alternatives
    ids = [o.car.car_id for o in r.offers]
    assert ids[0] == "D" and not r.offers[0].within_budget  # the SUV, over budget
    assert ids[1:] == ["C", "B", "A", "E"]  # then other categories within budget, cheapest first


def test_nothing_available():
    b = [Booking(car_id=c.car_id, start_at=START, end_at=END) for c in CARS]
    r = run(bookings=b)
    assert r.offers == [] and not r.alternatives


def test_car_without_office_terms_is_skipped():
    f = SearchFilters(start_at=START, end_at=END)
    r = search.search(CarSearchRequest(filters=f, cars=[car("Z", "CO-99", "sedan", 100)], bookings=[], terms=TERMS))
    assert r.offers == []
