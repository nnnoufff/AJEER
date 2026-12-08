"""Predictive maintenance of the oil change: when does the next one fall due, and does it fall due during a booking?

An estimate from facts the app records, in plain arithmetic the office can check:
  daily use     the odometer readings entered at returns in the last 30 days (first to last), else a default
  since service the latest reading minus the odometer at the last oil change (the office records it)
  days left     (interval - since service) / daily use
  conflict      an upcoming booking whose own distance would pass the limit
A booking by the day drives the car's average use; a km package (planned_km) drives exactly its km.
Only the oil change is predicted: it is the one item whose interval the manufacturers give in km. Brakes and tires are
inspected by condition at each service, so no distance is invented for them.
"""

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from ajeer_contracts.gateway import (
    CarMaintenance, MaintenanceConflict, MaintenanceDue, MaintenanceItem, MaintenanceResponse, MaintenanceStatus, RentalStatus,
)
from . import db
from .models import CarRow, CarServiceRow, RentalRow

# Oil change interval in km by make and model (lower case, English as the gateway stores them): (km, confirmed).
# confirmed = from the manufacturer or its regional dealer (Lexus Saudi 10,000; Nissan Middle East 10,000; Toyota Gulf 10,000;
# Ford Middle East 8,000; Rolls-Royce 15,000). The rest follow a service-indicator (Mercedes, BMW, Jeep ...) or have no regional
# figure: 10,000 km as a conservative cap for a rental car. Checked on the manufacturers' pages in December 2026.
OIL_RULES = [  # first match wins; the Hilux is diesel and the Toyota figure is for petrol, so it stays an estimate
    (("hilux",), 10_000, False),
    (("lexus",), 10_000, True),
    (("nissan", "patrol"), 10_000, True),
    (("toyota",), 10_000, True),
    (("ford",), 8_000, True),
    (("rolls",), 15_000, True),
]
DEFAULT_OIL_KM = 10_000


def oil_interval(make: str, model: str) -> tuple[int, bool]:
    name = f"{make} {model}".lower()
    for words, km, confirmed in OIL_RULES:
        if all(w in name for w in words):
            return km, confirmed
    return DEFAULT_OIL_KM, False


DEFAULT_DAILY_KM = 150  # a car with fewer than two readings
WINDOW = timedelta(days=30)
CRITICAL_DAYS = 7
SOON_DAYS = 30
DAY = timedelta(days=1)
OPEN = (RentalStatus.requested.value, RentalStatus.contracted.value, RentalStatus.active.value)
RETURNED = (RentalStatus.returned.value, RentalStatus.closed.value)
_ORDER = {MaintenanceStatus.critical: 0, MaintenanceStatus.soon: 1, MaintenanceStatus.ok: 2, MaintenanceStatus.unknown: 3}


@dataclass
class Booking:
    rental_id: str
    start: datetime
    end: datetime
    planned_km: int | None = None  # a km package; None = booked by the day


def daily_use(readings: list[tuple[datetime, int]], now: datetime) -> tuple[int, bool]:
    """(km per day, estimated). Readings are (when, odometer). A reading lower than an earlier one is a typing error: dropped."""
    clean: list[tuple[datetime, int]] = []
    for t, km in sorted(r for r in readings if now - r[0] <= WINDOW):
        if clean and km < clean[-1][1]:
            continue
        clean.append((t, km))
    if len(clean) < 2:
        return DEFAULT_DAILY_KM, True
    (t0, k0), (t1, k1) = clean[0], clean[-1]
    rate = round((k1 - k0) / max((t1 - t0) / DAY, 1))
    return (rate, False) if rate > 0 else (DEFAULT_DAILY_KM, True)


def status_of(remaining_km: int, days_left: int) -> MaintenanceStatus:
    if remaining_km <= 0 or days_left <= CRITICAL_DAYS:
        return MaintenanceStatus.critical
    return MaintenanceStatus.soon if days_left <= SOON_DAYS else MaintenanceStatus.ok


def due(item: MaintenanceItem, current_km: int | None, service_km: int | None, daily_km: int,
        interval_km: int = DEFAULT_OIL_KM, confirmed: bool = False) -> MaintenanceDue:
    interval = interval_km
    if current_km is None or service_km is None:
        return MaintenanceDue(item=item, interval_km=interval, interval_confirmed=confirmed, status=MaintenanceStatus.unknown)
    since = max(current_km - service_km, 0)
    remaining = interval - since
    days_left = max(math.ceil(remaining / daily_km), 0)
    return MaintenanceDue(item=item, interval_km=interval, interval_confirmed=confirmed, km_since_service=since,
                          remaining_km=remaining, days_left=days_left, status=status_of(remaining, days_left))


def find_conflict(items: list[MaintenanceDue], daily_km: int, bookings: list[Booking], now: datetime) -> MaintenanceConflict | None:
    """The first upcoming booking after which an item would be past its limit. Before it starts the car keeps its daily use."""
    for b in sorted(bookings, key=lambda b: b.start):
        if b.end <= now:
            continue
        starts_in = max(math.ceil((b.start - now) / DAY), 0)
        expected = b.planned_km if b.planned_km is not None else daily_km * max(math.ceil((b.end - b.start) / DAY), 1)
        for it in items:
            if it.remaining_km is not None and it.remaining_km - daily_km * starts_in < expected:
                return MaintenanceConflict(rental_id=b.rental_id, item=it.item, starts_in_days=starts_in,
                                           expected_km=expected, estimated=b.planned_km is None)
    return None


def car_maintenance(car_id: str, make: str, model: str, readings: list[tuple[datetime, int]], services: dict[str, int],
                    bookings: list[Booking], now: datetime) -> CarMaintenance:
    current = max((km for _, km in readings), default=None)
    daily, estimated = daily_use(readings, now)
    interval, confirmed = oil_interval(make, model)
    items = [due(it, current, services.get(it.value), daily, interval, confirmed) for it in MaintenanceItem]
    known = [i for i in items if i.status is not MaintenanceStatus.unknown]
    worst = min((i.status for i in known), key=_ORDER.get, default=MaintenanceStatus.unknown)
    return CarMaintenance(car_id=car_id, make=make, model=model, current_km=current, daily_km=daily, daily_km_estimated=estimated,
                          status=worst, items=items, conflict=find_conflict(known, daily, bookings, now))


def fleet(company_id: str, now: datetime | None = None) -> MaintenanceResponse:
    """Every car of the office: critical first, then soon, ok, and the cars with no service record last."""
    now = now or datetime.now(timezone.utc)
    with db.session() as s:
        cars = list(s.scalars(select(CarRow).where(CarRow.company_id == company_id).order_by(CarRow.car_id)))
        rentals = list(s.scalars(select(RentalRow).where(RentalRow.company_id == company_id)))
        services: dict[str, dict[str, int]] = {}
        for sv in s.scalars(select(CarServiceRow).where(CarServiceRow.car_id.in_([c.car_id for c in cars]))):
            services.setdefault(sv.car_id, {})[sv.item] = sv.odometer_km
        out = []
        for c in cars:
            mine = [r for r in rentals if r.car_id == c.car_id]
            readings = [(_utc(r.received_at), r.odometer_km) for r in mine
                        if r.status in RETURNED and r.odometer_km is not None and r.received_at]
            bookings = [Booking(r.rental_id, _utc(r.start_at), _utc(r.end_at)) for r in mine if r.status in OPEN]
            out.append(car_maintenance(c.car_id, c.make, c.model, readings, services.get(c.car_id, {}), bookings, now))
    out.sort(key=lambda m: (_ORDER[m.status], m.car_id))
    return MaintenanceResponse(cars=out)


def record_service(car_id: str, item: MaintenanceItem, odometer_km: int, now: datetime | None = None) -> None:
    """The office says: this item was serviced when the odometer read this. Replaces the earlier record."""
    now = now or datetime.now(timezone.utc)
    with db.session() as s:
        db._get(s, CarRow, car_id, "car")
        row = s.get(CarServiceRow, (car_id, item.value))
        if row:
            row.odometer_km, row.at = odometer_km, now
        else:
            s.add(CarServiceRow(car_id=car_id, item=item.value, odometer_km=odometer_km, at=now))
        db._audit(s, "car_service", None, {"car_id": car_id, "item": item.value, "odometer_km": odometer_km})


def one(car_id: str, now: datetime | None = None) -> CarMaintenance:
    company_id = db.get_car(car_id).company_id
    return next(m for m in fleet(company_id, now).cars if m.car_id == car_id)


def _utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
