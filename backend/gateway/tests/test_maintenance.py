"""Predictive maintenance: daily use from the odometer, days left per item, status, and the clash with a booking."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from ajeer_contracts.gateway import MaintenanceItem, MaintenanceStatus
from ajeer_contracts.policy import PolicyTerms
from app import db, main, maintenance
from app.maintenance import Booking, DEFAULT_DAILY_KM
from app.models import RentalRow

NOW = datetime(2026, 6, 30, 12, 0, tzinfo=timezone.utc)
D = timedelta(days=1)
OIL = MaintenanceItem.oil
S = MaintenanceStatus


# ---------- daily use ----------

def test_daily_use_is_the_first_to_last_reading_over_the_days_between():
    assert maintenance.daily_use([(NOW - 10 * D, 38_800), (NOW - 2 * D, 40_400)], NOW) == (200, False)


def test_fewer_than_two_readings_use_the_default_and_say_it_is_an_estimate():
    assert maintenance.daily_use([], NOW) == (DEFAULT_DAILY_KM, True)
    assert maintenance.daily_use([(NOW - D, 40_000)], NOW) == (DEFAULT_DAILY_KM, True)


def test_readings_older_than_30_days_are_ignored():
    old = [(NOW - 60 * D, 10_000), (NOW - 40 * D, 20_000)]
    assert maintenance.daily_use(old, NOW) == (DEFAULT_DAILY_KM, True)


def test_a_reading_lower_than_an_earlier_one_is_a_typing_error():
    readings = [(NOW - 10 * D, 40_000), (NOW - 6 * D, 4_100), (NOW - 2 * D, 40_800)]
    assert maintenance.daily_use(readings, NOW) == (100, False)


def test_a_car_that_did_not_move_falls_back_to_the_default():
    assert maintenance.daily_use([(NOW - 5 * D, 40_000), (NOW - D, 40_000)], NOW) == (DEFAULT_DAILY_KM, True)


# ---------- one item ----------

def test_days_left_is_the_remaining_km_over_the_daily_use():
    d = maintenance.due(OIL, current_km=48_800, service_km=40_000, daily_km=200)
    assert (d.km_since_service, d.remaining_km, d.days_left, d.status) == (8_800, 1_200, 6, S.critical)


def test_status_boundaries_in_days():
    # remaining km chosen so that days_left = 7, 8, 30, 31 at 100 km a day
    got = [maintenance.due(OIL, 10_000 - r, 0, 100).status for r in (700, 800, 3_000, 3_100)]
    assert got == [S.critical, S.soon, S.soon, S.ok]


def test_past_the_limit_is_critical_with_zero_days():
    d = maintenance.due(OIL, current_km=52_000, service_km=40_000, daily_km=200)
    assert (d.remaining_km, d.days_left, d.status) == (-2_000, 0, S.critical)


def test_without_a_service_record_or_a_reading_it_is_unknown_not_ok():
    assert maintenance.due(OIL, 40_000, None, 200).status is S.unknown
    assert maintenance.due(OIL, None, 30_000, 200).status is S.unknown


def test_the_interval_is_the_cars_own_and_says_if_it_is_confirmed():
    d = maintenance.due(OIL, 20_000, 0, 100, interval_km=15_000, confirmed=True)
    assert (d.interval_km, d.interval_confirmed, d.remaining_km) == (15_000, True, -5_000)


def test_only_the_oil_change_is_predicted():
    assert list(MaintenanceItem) == [OIL]  # brakes and tires have no manufacturer interval in km


@pytest.mark.parametrize("make, model, km, confirmed", [
    ("Lexus", "LX 600", 10_000, True),
    ("Nissan", "Patrol SE", 10_000, True),
    ("Toyota", "Land Cruiser GXR", 10_000, True),
    ("Toyota", "Hilux", 10_000, False),  # diesel: the Toyota figure is for petrol
    ("Ford", "Taurus", 8_000, True),
    ("Rolls-Royce", "Cullinan", 15_000, True),
    ("Mercedes-Benz", "G63", 10_000, False),  # follows its service indicator: a conservative cap
    ("Jeep", "Wrangler", 10_000, False),
    ("Unknown", "X", 10_000, False),
])
def test_oil_interval_by_make_and_model(make, model, km, confirmed):
    assert maintenance.oil_interval(make, model) == (km, confirmed)


# ---------- clash with a booking ----------

def items(remaining=1_200, daily=200):
    return [maintenance.due(OIL, 40_000 + (10_000 - remaining), 40_000, daily)]


def test_a_booking_by_the_day_that_would_pass_the_limit_is_a_clash():
    # 1,200 km left, 200 a day: 4 days to the start leave 400; five days of use is 1,000
    b = Booking("R-1", NOW + 4 * D, NOW + 9 * D)
    c = maintenance.find_conflict(items(), 200, [b], NOW)
    assert (c.rental_id, c.item, c.starts_in_days, c.expected_km, c.estimated) == ("R-1", OIL, 4, 1_000, True)


def test_a_km_package_uses_its_own_distance_and_is_not_an_estimate():
    small = Booking("R-1", NOW + 4 * D, NOW + 9 * D, planned_km=300)
    big = Booking("R-2", NOW + 4 * D, NOW + 9 * D, planned_km=900)
    assert maintenance.find_conflict(items(), 200, [small], NOW) is None  # 400 left >= 300
    c = maintenance.find_conflict(items(), 200, [big], NOW)
    assert c.expected_km == 900 and c.estimated is False


def test_a_short_booking_that_fits_before_the_limit_is_no_clash():
    assert maintenance.find_conflict(items(), 200, [Booking("R-1", NOW + D, NOW + 2 * D)], NOW) is None


def test_a_booking_that_already_ended_is_ignored():
    assert maintenance.find_conflict(items(remaining=-500), 200, [Booking("R-1", NOW - 5 * D, NOW - 3 * D)], NOW) is None


def test_a_car_past_its_limit_clashes_with_any_booking():
    assert maintenance.find_conflict(items(remaining=-500), 200, [Booking("R-1", NOW + 20 * D, NOW + 21 * D)], NOW)


def test_the_first_clashing_booking_is_reported():
    early = Booking("R-1", NOW + D, NOW + 2 * D)  # fits
    late = Booking("R-2", NOW + 5 * D, NOW + 9 * D)  # does not
    assert maintenance.find_conflict(items(), 200, [late, early], NOW).rental_id == "R-2"


def test_an_item_with_no_record_cannot_clash():
    unknown = [maintenance.due(OIL, 40_000, None, 200)]
    assert maintenance.find_conflict(unknown, 200, [Booking("R-1", NOW + D, NOW + 30 * D)], NOW) is None


# ---------- the fleet, from the database ----------

@pytest.fixture(autouse=True)
def fresh_db():
    db.configure("sqlite://")
    db.seed_demo()
    yield


def rental(rid, car="CAR-0007", status="closed", odo=None, received=None, start=None, end=None):
    start = start or (received or NOW) - 2 * D
    end = end or start + 2 * D
    with db.session() as s:
        s.add(RentalRow(rental_id=rid, company_id="CO-01", car_id=car, renter_id="U-002", insurance_type="comprehensive",
                        start_at=start, end_at=end, total_sar=Decimal(360), status=status, odometer_km=odo,
                        received_at=received, created_at=start))


def seeded_camry():
    rental("R-1", odo=38_800, received=NOW - 10 * D)
    rental("R-2", odo=40_400, received=NOW - 2 * D)  # 1,600 km in 8 days: 200 a day
    maintenance.record_service("CAR-0007", OIL, 31_600, NOW)  # 8,800 km ago
    rental("R-3", status="contracted", start=NOW + 4 * D, end=NOW + 9 * D)


def test_fleet_computes_the_car_from_its_returns_services_and_bookings():
    seeded_camry()
    car = next(c for c in maintenance.fleet("CO-01", NOW).cars if c.car_id == "CAR-0007")
    assert (car.current_km, car.daily_km, car.daily_km_estimated, car.status) == (40_400, 200, False, S.critical)
    oil = next(i for i in car.items if i.item is OIL)
    assert (oil.remaining_km, oil.days_left) == (1_200, 6)
    assert car.conflict.rental_id == "R-3" and car.conflict.item is OIL


def test_cars_with_no_record_are_unknown_and_listed_last():
    seeded_camry()
    cars = maintenance.fleet("CO-01", NOW).cars
    assert cars[0].car_id == "CAR-0007" and cars[-1].status is S.unknown
    assert all(c.status is S.unknown for c in cars[1:])


def test_recording_a_service_again_replaces_the_earlier_record():
    seeded_camry()
    maintenance.record_service("CAR-0007", OIL, 40_000, NOW)  # oil changed just now
    car = maintenance.one("CAR-0007", NOW)
    oil = next(i for i in car.items if i.item is OIL)
    assert (oil.km_since_service, oil.status) == (400, S.ok) and car.conflict is None


def test_a_toyota_car_reads_its_interval_from_the_table():
    seeded_camry()
    oil = maintenance.one("CAR-0007", NOW).items[0]  # Toyota Camry
    assert (oil.interval_km, oil.interval_confirmed) == (10_000, True)


def test_only_the_cars_of_the_company():
    ids = {c.car_id for c in maintenance.fleet("CO-02", NOW).cars}
    assert "CAR-0007" not in ids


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


def test_api_office_reads_its_fleet_and_records_a_service(api):
    h = login(api, "0500000101", "office")
    assert api.get("/companies/CO-01/maintenance", headers=h).status_code == 200
    r = api.post("/cars/CAR-0007/service", json={"item": "oil", "odometer_km": 40_000}, headers=h)
    assert r.status_code == 200 and r.json()["car_id"] == "CAR-0007"


def test_api_another_office_and_renters_cannot_read_or_record(api):
    other, renter = login(api, "0500000104", "office"), login(api, "0500000002")
    assert api.get("/companies/CO-01/maintenance", headers=other).status_code == 403
    assert api.get("/companies/CO-01/maintenance", headers=renter).status_code == 403
    body = {"item": "oil", "odometer_km": 40_000}
    assert api.post("/cars/CAR-0007/service", json=body, headers=other).status_code == 403
    assert api.post("/cars/CAR-0007/service", json=body, headers=renter).status_code == 403


def test_api_a_negative_odometer_is_rejected(api):
    h = login(api, "0500000101", "office")
    assert api.post("/cars/CAR-0007/service", json={"item": "oil", "odometer_km": -5}, headers=h).status_code == 422


def test_mock_mode_returns_the_fixture(monkeypatch):
    monkeypatch.setattr(main.settings, "mock", True)
    r = TestClient(main.app).get("/companies/CO-01/maintenance")
    assert r.status_code == 200 and r.json()["cars"][0]["status"] == "critical"
