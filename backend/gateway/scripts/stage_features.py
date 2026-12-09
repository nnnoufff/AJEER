"""Data to show reputation, the deposit suggestion and predictive maintenance on the real catalog (office CO-11, شركة 76).

  cd backend/gateway
  python scripts/stage_features.py            # adds the data (safe to run again: it replaces its own rows)
  python scripts/stage_features.py --clear    # removes only what this script added

It writes straight into the database (DATABASE_URL, like the gateway) and never touches other rows. Everything it adds has
an id starting with "S-" (rentals) or "U-9" (renters), so --clear knows what is its own.

The story, dates relative to today:
  فهد    trusted  6 rentals on time, asks for the Rolls-Royce Cullinan in 5 days (a request waiting for the office)
  ريم    new      no history, asks for a Mercedes G63 in 2 days
  خالد   watch    5 rentals, 3 of them late, asks for the third Mercedes of the office
  Cullinan: last oil change leaves 600 km, about 4 days at its daily use, and Fahd's booking starts after that: a clash.
  Wraith and G63: oil change due soon. The other cars have no service record (unknown) until the office records one.
  Taurus (the live demo car): 500 km left on the oil, so a booking by Fahd for tomorrow shows a maintenance clash.
Renters sign in with phone 05598765xx and the password printed at the end (demo accounts only).
"""

import argparse
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, func, select  # noqa: E402

from app import auth, db  # noqa: E402
from app.models import CarRow, CarServiceRow, RentalRow, UserRow  # noqa: E402

COMPANY = "CO-11"
PASSWORD = "ajeer123"
NOW = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)

RENTERS = [  # id, name, phone
    ("U-901", "فهد", "0559876543"),
    ("U-902", "ريم", "0501112233"),
    ("U-903", "خالد", "0506667788"),
]
# The cars of the story (catalog.json): Cullinan, Wraith, G63, C200.
CULLINAN, WRAITH, G63, C200 = "CAR-1101", "CAR-1102", "CAR-1103", "CAR-1105"
TAURUS = "CAR-1115"  # the car of the live demo booking (sedan, 2024, 575 SAR a day)


def returned(rid: str, renter: str, car: str, days_ago_end: int, days: int, odometer: int, late_hours: int = 0, total: int = 3000):
    """A finished rental: closed, the car came back (late_hours after the agreed time) with this odometer reading."""
    end = NOW - timedelta(days=days_ago_end)
    return RentalRow(
        rental_id=rid, company_id=COMPANY, car_id=car, renter_id=renter, insurance_type="comprehensive",
        start_at=end - timedelta(days=days), end_at=end, total_sar=Decimal(total), status="closed",
        odometer_km=odometer, received_at=end + timedelta(hours=late_hours), created_at=end - timedelta(days=days + 2),
    )


def request(rid: str, renter: str, car: str, starts_in: int, days: int, total: int):
    start = NOW + timedelta(days=starts_in)
    return RentalRow(
        rental_id=rid, company_id=COMPANY, car_id=car, renter_id=renter, insurance_type="comprehensive",
        start_at=start, end_at=start + timedelta(days=days), total_sar=Decimal(total), status="requested", created_at=NOW,
    )


def rentals() -> list[RentalRow]:
    rows = []
    # Fahd: six on-time rentals, none with problems. Two of them are the Cullinan's recent returns that give its daily use:
    # 49,700 km 20 days ago, 52,400 km 2 days ago = 150 km a day.
    rows += [returned("S-F1", "U-901", "CAR-1106", 90, 3, 20_000), returned("S-F2", "U-901", "CAR-1107", 75, 2, 24_000),
             returned("S-F3", "U-901", "CAR-1110", 60, 4, 30_000), returned("S-F4", "U-901", "CAR-1111", 45, 3, 33_000)]
    rows += [returned("S-F5", "U-901", CULLINAN, 20, 3, 49_700, total=22_500), returned("S-F6", "U-901", CULLINAN, 2, 2, 52_400, total=15_000)]
    # Khaled: five rentals, three returned late.
    rows += [returned("S-K1", "U-903", "CAR-1108", 80, 3, 18_000, late_hours=4), returned("S-K2", "U-903", "CAR-1109", 66, 2, 21_000),
             returned("S-K3", "U-903", "CAR-1113", 52, 3, 15_000, late_hours=5), returned("S-K4", "U-903", "CAR-1114", 38, 2, 17_000),
             returned("S-K5", "U-903", "CAR-1115", 24, 3, 40_000, late_hours=6)]
    # The Wraith and the G63: two returns each so their daily use is known (120 and 180 km a day).
    rows += [returned("S-W1", "U-901", WRAITH, 23, 2, 38_800), returned("S-W2", "U-901", WRAITH, 3, 2, 41_200),
             returned("S-G1", "U-901", G63, 22, 2, 28_200), returned("S-G2", "U-901", G63, 2, 2, 31_800)]
    # The Taurus: Khaled returned it 24 days ago at 40,000 km (above); Fahd returned it 3 days ago at 43,150 km = 150 km a day.
    # Its oil change is nearly due (250 km left), so the booking Fahd makes live (3 days = 450 km) clashes with it.
    rows += [returned("S-F7", "U-901", TAURUS, 3, 3, 43_150, total=1_725)]
    # The requests the office sees besides the one Fahd makes live: Reem (new) and Khaled (watch).
    rows += [request("S-0434", "U-902", G63, 2, 2, 8_000), request("S-0435", "U-903", C200, 3, 2, 3_000)]
    return rows


# Odometer of the last oil change, so that the km left matches the story.
SERVICES = {
    CULLINAN: 52_400 - 14_400,  # interval 15,000: 600 km left
    WRAITH: 41_200 - 11_500,  # 15,000: 3,500 km left, "soon"
    G63: 31_800 - 8_300,  # 10,000: 1,700 km left, "soon"
    TAURUS: 43_150 - 7_750,  # Ford 8,000: 250 km left, 2 days: critical; a 3-day booking (450 km) clashes
}


def clear(s, users: bool = False) -> None:
    """Removes the staged rentals and service records. The staged renters stay (they may have rentals of their own,
    e.g. a test booking made by hand) and are only refreshed; --clear removes the ones nobody else uses."""
    s.execute(delete(RentalRow).where(RentalRow.rental_id.like("S-%")))
    s.execute(delete(CarServiceRow).where(CarServiceRow.car_id.in_(list(SERVICES))))
    if users:
        for uid, *_ in RENTERS:
            if not s.scalar(select(func.count()).select_from(RentalRow).where(RentalRow.renter_id == uid)):
                s.execute(delete(UserRow).where(UserRow.user_id == uid))


ARCHIVE = ("U-990", "حساب اختبار", "0500000990")


def park_test_rentals(s) -> int:
    """Rentals the staged renters made by hand (tests, rehearsals) change their reputation (late, damage, fees), clutter
    their bookings list, and a booking still open on the Taurus blocks the live one. Move them to a separate test account;
    the ones not finished are cancelled (nothing is deleted) and the cars they held are free again."""
    s.merge(UserRow(user_id=ARCHIVE[0], role="renter", name=ARCHIVE[1], phone=ARCHIVE[2],
                    password_hash=auth.hash_password(PASSWORD), licence_expiry=date(2029, 12, 31)))
    s.flush()
    ids = [r[0] for r in RENTERS] + [ARCHIVE[0]]
    mine = list(s.scalars(select(RentalRow).where(RentalRow.renter_id.in_(ids), ~RentalRow.rental_id.like("S-%"))))
    cars = {CULLINAN, WRAITH, G63, C200, TAURUS}
    for r in mine:
        r.renter_id = ARCHIVE[0]
        if r.status != "closed":
            r.status = "cancelled"
            cars.add(r.car_id)
    for car in cars:
        row = s.get(CarRow, car)
        if row is not None and row.company_id == COMPANY and row.status != "available":
            row.status = "available"
    return len(mine)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--clear", action="store_true", help="remove what this script added")
    a = p.parse_args()
    db.configure()
    db.init_db()
    with db.session() as s:
        clear(s, a.clear)
        if a.clear:
            print("Removed the staged renters, rentals and service records.")
            return
        missing = [c for c in (CULLINAN, WRAITH, G63, C200, TAURUS) if s.get(CarRow, c) is None]
        if missing:
            sys.exit(f"Cars {missing} are not in the database: start the gateway once so it loads the catalog (catalog.json).")
        pw = auth.hash_password(PASSWORD)
        for uid, name, phone in RENTERS:
            s.merge(UserRow(user_id=uid, role="renter", name=name, phone=phone, password_hash=pw, licence_expiry=date(2029, 12, 31)))
        s.flush()
        parked = park_test_rentals(s)
        if parked:
            print(f"Moved {parked} hand-made test rentals of the demo renters to the test account {ARCHIVE[1]}.")
        rows = rentals()
        s.add_all(rows)
        for car, km in SERVICES.items():
            s.add(CarServiceRow(car_id=car, item="oil", odometer_km=km, at=NOW))
    print(f"Added {len(RENTERS)} renters, {len(rows)} rentals, {len(SERVICES)} oil-change records for {COMPANY}.")
    print(f"Renter logins (password {PASSWORD}): " + ", ".join(f"{n} {ph}" for _, n, ph in RENTERS))


if __name__ == "__main__":
    main()
