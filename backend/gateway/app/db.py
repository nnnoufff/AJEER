"""PostgreSQL access — Member 4.

Tables (app/models.py): companies, users (role renter | office, company_id for office), cars, rentals (bookings),
photos, return_reports, report_damages, payments, audit_log.
Car availability for dates is computed from rentals (bookings); it is not stored on the car.

Errors: NotFound (404), Conflict (409) and lifecycle.InvalidTransition (409) are turned into JSON in main.py.
"""

import json
import math
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import create_engine, func, inspect, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from ajeer_contracts.common import Car, CarStatus, Company, InsuranceType
from ajeer_contracts.decision import Booking
from ajeer_contracts.gateway import (
    BookingRequest,
    FleetCounts,
    OfficeDashboard,
    PaymentPurpose,
    PaymentStatus,
    PickupRequest,
    Rental,
    RentalStatus,
    ReturnRequest,
    Role,
)
from ajeer_contracts.mock import load_fixture
from app import lifecycle
from app.config import settings
from app.integrations import payment, tajeer
from app.models import AuditRow, Base, CarRow, CompanyRow, CounterRow, OfficeTermsRow, PaymentRow, RentalRow, UserRow

# Bookings in these statuses hold the car for their dates. rejected, cancelled and closed free it.
SEED_OFFICES = Path(__file__).with_name("seed_offices.json")
CATALOG = Path(__file__).with_name("catalog.json")  # the real offices and cars
HOLDS_CAR = (RentalStatus.requested, RentalStatus.contracted, RentalStatus.active, RentalStatus.returned)
# The office day (dashboard "today") is in Saudi time.
RIYADH = timezone(timedelta(hours=3))


class NotFound(LookupError):
    def __init__(self, what: str, key: str):
        super().__init__(f"{what} {key} not found")
        self.code = f"{what}_not_found"


class Conflict(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


# ---------- Engine and sessions ----------

_engine: Engine | None = None
_sessions: sessionmaker | None = None


def _url(url: str) -> str:
    # The requirements install psycopg 3; SQLAlchemy's plain "postgresql://" means psycopg2.
    return "postgresql+psycopg://" + url.removeprefix("postgresql://") if url.startswith("postgresql://") else url


def configure(url: str | None = None) -> Engine:
    """Connect to DATABASE_URL (or url, e.g. sqlite in tests) and create missing tables."""
    global _engine, _sessions
    url = _url(url or settings.database_url)
    kw = {"connect_args": {"check_same_thread": False}} if url.startswith("sqlite") else {"pool_pre_ping": True}
    if url in ("sqlite://", "sqlite:///:memory:"):
        from sqlalchemy.pool import StaticPool  # one shared in-memory database

        kw["poolclass"] = StaticPool
    _engine = create_engine(url, **kw)
    _sessions = sessionmaker(_engine, expire_on_commit=False)
    Base.metadata.create_all(_engine)
    _add_missing_columns(_engine)
    return _engine


def _add_missing_columns(engine: Engine) -> None:
    """create_all() never changes an existing table: add the nullable columns that came later (no migration tool
    in the MVP). Only nullable columns without a default may be added this way."""
    have = {t: {c["name"] for c in inspect(engine).get_columns(t)} for t in inspect(engine).get_table_names()}
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            for col in table.columns:
                if table.name in have and col.name not in have[table.name] and col.nullable:
                    conn.execute(text(f'ALTER TABLE {table.name} ADD COLUMN {col.name} {col.type.compile(engine.dialect)}'))
        # Columns that became optional later (photo location). PostgreSQL only: SQLite cannot drop NOT NULL in place
        # (a SQLite file from before needs a new database).
        if engine.dialect.name == "postgresql" and "photos" in have:
            for col in ("lat", "lng"):
                conn.execute(text(f"ALTER TABLE photos ALTER COLUMN {col} DROP NOT NULL"))


@contextmanager
def session() -> Iterator[Session]:
    if _sessions is None:
        configure()
    with _sessions() as s, s.begin():
        yield s


def init_db(seed: bool = True) -> None:
    """Create the tables; on an empty database add the real offices and their cars (catalog.json)."""
    configure()
    if seed:
        seed_catalog()


def seed_catalog() -> bool:
    """The real offices, their cars and one staff login per office, on an empty database. False if it had data.
    Office logins get SEED_OFFICE_PASSWORD; without it no office login is created (the offices sign up instead)."""
    with session() as s:
        if s.scalar(select(func.count()).select_from(CompanyRow)):
            return False
        data = json.loads(CATALOG.read_text(encoding="utf-8"))
        for c in data["companies"]:
            s.add(CompanyRow(**c))
        s.flush()
        for c in data["cars"]:
            fields = {k: v for k, v in c.items() if k != "source"}  # source: the photo folder, for load_catalog.py
            s.add(CarRow(**{**fields, "daily_rate_sar": Decimal(str(c["daily_rate_sar"]))}))
        if settings.seed_office_password:
            from app.auth import hash_password  # noqa: PLC0415 — auth imports db

            pw = hash_password(settings.seed_office_password)
            for u in data["users"]:
                s.add(UserRow(**u, role=Role.office.value, password_hash=pw))
        return True


def seed_demo() -> None:
    """Example data from contracts/fixtures/gateway (all names are marked [مثال]). Tests only: the app seeds the real
    catalog (seed_catalog)."""
    with session() as s:
        if s.scalar(select(func.count()).select_from(CompanyRow)):
            return
        offices = json.loads(SEED_OFFICES.read_text(encoding="utf-8"))  # offices with a real published policy
        for c in load_fixture("gateway/companies.json")["companies"] + offices["companies"]:
            s.add(CompanyRow(**c))
        s.flush()
        for c in load_fixture("gateway/cars.json")["cars"] + offices["cars"]:
            s.add(CarRow(**{**c, "daily_rate_sar": Decimal(str(c["daily_rate_sar"]))}))  # tank: category default
        renter = load_fixture("gateway/login.json")
        office = load_fixture("gateway/login_office.json")
        pw = _demo_password_hash()
        s.add(UserRow(user_id=renter["user_id"], role=Role.renter.value, name=renter["name"], phone="0500000002",
                      password_hash=pw, licence_expiry=date(2029, 12, 31)))  # example licence
        s.add(UserRow(user_id=office["user_id"], role=Role.office.value, name=office["name"], phone="0500000101",
                      company_id=office["company_id"], password_hash=pw))
        for u in offices.get("users", []):
            s.add(UserRow(**u, role=Role.office.value, password_hash=pw))


# Demo accounts only (seeded examples, never real people). Real accounts set their own password at signup.
DEMO_PASSWORD = "ajeer123"
_demo_hash: str | None = None


def _demo_password_hash() -> str:
    global _demo_hash
    if _demo_hash is None:
        from app.auth import hash_password  # auth imports db

        _demo_hash = hash_password(DEMO_PASSWORD)
    return _demo_hash


def _next_id(s: Session, row_type, name: str, fmt: str) -> str:
    """Next free id from a counter. Skips ids already taken (the seeded examples use the same ranges)."""
    row = s.execute(select(CounterRow).where(CounterRow.name == name).with_for_update()).scalar_one_or_none()
    if row is None:
        row = CounterRow(name=name, value=0)
        s.add(row)
    while True:
        row.value += 1
        key = fmt.format(row.value)
        if s.get(row_type, key) is None:
            s.flush()
            return key


def _audit(s: Session, event: str, actor_id: str | None, details: dict) -> None:
    s.add(AuditRow(at=datetime.now(timezone.utc), event=event, actor_id=actor_id, details=details))


def _get(s: Session, row_type, key: str, what: str):
    row = s.get(row_type, key)
    if row is None:
        raise NotFound(what, key)
    return row


# ---------- Users (auth.py builds on these) ----------

def create_user(role: Role, name: str, phone: str, company_id: str | None = None, password_hash: str | None = None) -> UserRow:
    with session() as s:
        if s.scalar(select(UserRow).where(UserRow.phone == phone, UserRow.role == role.value)):
            raise Conflict("phone_taken", "an account with this phone already exists")
        user = UserRow(user_id=_next_id(s, UserRow, "user", "U-{:03d}"), role=role.value, name=name, phone=phone,
                       company_id=company_id, password_hash=password_hash)
        s.add(user)
        return user


def create_company(name: str, city: str, address: str = "") -> Company:
    with session() as s:
        row = CompanyRow(company_id=_next_id(s, CompanyRow, "company", "CO-{:02d}"), name=name, city=city, address=address)
        s.add(row)
        return _company(row)


def get_user(user_id: str) -> UserRow:
    with session() as s:
        return _get(s, UserRow, user_id, "user")


def user_by_phone(phone: str, role: Role) -> UserRow | None:
    with session() as s:
        return s.scalar(select(UserRow).where(UserRow.phone == phone, UserRow.role == role.value))


# ---------- Companies and cars ----------

def _company(row: CompanyRow) -> Company:
    return Company(company_id=row.company_id, name=row.name, city=row.city, address=row.address)


# Tank size when the office has not given it: a typical tank for the category (shown as an estimate in the fee).
DEFAULT_TANK_LITERS = {"sedan": 60, "family": 65, "suv": 80}


def tank_liters(car: Car) -> tuple[int, bool]:
    """(liters, estimated): the car's own tank, or the category's typical tank."""
    if car.tank_liters:
        return car.tank_liters, False
    return DEFAULT_TANK_LITERS.get(car.category.value, 60), True


def _car(row: CarRow) -> Car:
    return Car(car_id=row.car_id, company_id=row.company_id, make=row.make, model=row.model, year=row.year,
               plate=row.plate, category=row.category, seats=row.seats, daily_rate_sar=float(row.daily_rate_sar),
               status=row.status, tank_liters=row.tank_liters, photo_urls=row.photo_urls or [])


def list_companies() -> list[Company]:
    with session() as s:
        return [_company(r) for r in s.scalars(select(CompanyRow).order_by(CompanyRow.company_id))]


def office_form(company_id: str) -> dict | None:
    """The terms the office entered itself (OfficeTermsRow), or None."""
    with session() as s:
        row = s.get(OfficeTermsRow, company_id)
        if row is None:
            return None
        return {"insurance_type": row.insurance_type, "min_driver_age": row.min_driver_age,
                "deductible_sar": float(row.deductible_sar) if row.deductible_sar is not None else None,
                "updated_at": row.updated_at}


def save_office_form(company_id: str, insurance_type: InsuranceType, deductible_sar: float | None,
                     min_driver_age: int | None, actor_id: str | None) -> dict:
    """A deductible only applies to comprehensive insurance (TGA 4801 Art. 42: as written in the car's insurance)."""
    if insurance_type is InsuranceType.comprehensive and deductible_sar is None:
        raise Conflict("deductible_missing", "comprehensive insurance needs the deductible from the insurance policy")
    with session() as s:
        _get(s, CompanyRow, company_id, "company")
        row = s.get(OfficeTermsRow, company_id) or OfficeTermsRow(company_id=company_id)
        row.insurance_type = insurance_type.value
        row.deductible_sar = Decimal(str(deductible_sar)) if insurance_type is InsuranceType.comprehensive else None
        row.min_driver_age, row.updated_at, row.updated_by = min_driver_age, datetime.now(timezone.utc), actor_id
        s.add(row)
        _audit(s, "office_terms_saved", actor_id, {"company_id": company_id, "insurance_type": insurance_type.value,
                                                    "deductible_sar": deductible_sar, "min_driver_age": min_driver_age})
    return office_form(company_id)


def company_cars(company_id: str) -> list[Car]:
    with session() as s:
        _get(s, CompanyRow, company_id, "company")
        return [_car(r) for r in s.scalars(select(CarRow).where(CarRow.company_id == company_id).order_by(CarRow.car_id))]


def get_car(car_id: str) -> Car:
    with session() as s:
        return _car(_get(s, CarRow, car_id, "car"))


def add_car(company_id: str, car: Car) -> Car:
    """The car id is assigned here; company_id comes from the path, not the body."""
    with session() as s:
        _get(s, CompanyRow, company_id, "company")
        if s.scalar(select(CarRow).where(CarRow.plate == car.plate)):
            raise Conflict("plate_taken", f"a car with plate {car.plate} already exists")
        row = CarRow(car_id=_next_id(s, CarRow, "car", "CAR-{:04d}"), company_id=company_id, make=car.make, model=car.model,
                     year=car.year, plate=car.plate, category=car.category.value, seats=car.seats,
                     daily_rate_sar=Decimal(str(car.daily_rate_sar)), status=car.status.value,
                     tank_liters=car.tank_liters, photo_urls=[])
        s.add(row)
        _audit(s, "car_added", None, {"car_id": row.car_id, "company_id": company_id})
        return _car(row)


def set_car_status(car_id: str, status: CarStatus) -> Car:
    with session() as s:
        row = _get(s, CarRow, car_id, "car")
        row.status = status.value
        _audit(s, "car_status", None, {"car_id": car_id, "status": status.value})
        return _car(row)


def _overlapping(s: Session, start_at: datetime, end_at: datetime, car_ids: list[str] | None = None):
    q = select(RentalRow).where(RentalRow.status.in_([x.value for x in HOLDS_CAR]),
                                RentalRow.start_at < end_at, RentalRow.end_at > start_at)
    if car_ids is not None:
        q = q.where(RentalRow.car_id.in_(car_ids))
    return list(s.scalars(q))


# Never offered to renters: in maintenance, or back from a rental and not yet cleared by the office's review
# (it may have damage). The office's own pages still show them.
HIDDEN_FROM_RENTERS = (CarStatus.maintenance.value, CarStatus.awaiting_review.value)


def search_inputs(start_at: datetime, end_at: datetime, city: str | None) -> tuple[list[Car], list[Booking]]:
    """Cars a renter can book (not HIDDEN_FROM_RENTERS, in the city if given) and their bookings overlapping
    [start_at, end_at].
    The ranking and the budget logic are in decision /search (Member 3), not here."""
    with session() as s:
        q = select(CarRow).join(CompanyRow).where(CarRow.status.not_in(HIDDEN_FROM_RENTERS))
        if city:
            q = q.where(CompanyRow.city == city)
        cars = list(s.scalars(q.order_by(CarRow.car_id)))
        rentals = _overlapping(s, start_at, end_at, [c.car_id for c in cars])
        return [_car(c) for c in cars], [Booking(car_id=r.car_id, start_at=r.start_at, end_at=r.end_at) for r in rentals]


# ---------- Rentals ----------

def car_available(car_id: str, start_at: datetime, end_at: datetime) -> bool:
    """Bookable (not HIDDEN_FROM_RENTERS) and no booking holding the car over these dates (computed, never stored)."""
    with session() as s:
        car = _get(s, CarRow, car_id, "car")
        return car.status not in HIDDEN_FROM_RENTERS and not _overlapping(s, start_at, end_at, [car_id])


def rental_days(start_at: datetime, end_at: datetime) -> int:
    """Started days count as full days, at least one (same rule as the pages)."""
    return max(1, math.ceil((end_at - start_at) / timedelta(days=1)))


def _rental(s: Session, row: RentalRow) -> Rental:
    company, car, renter = s.get(CompanyRow, row.company_id), s.get(CarRow, row.car_id), s.get(UserRow, row.renter_id)
    return Rental(rental_id=row.rental_id, company_id=row.company_id, company_name=company.name, car_id=row.car_id,
                  renter_id=row.renter_id, renter_name=renter.name, car_make=car.make, car_model=car.model,
                  car_year=car.year, plate=car.plate, insurance_type=row.insurance_type, start_at=row.start_at,
                  end_at=row.end_at, total_sar=float(row.total_sar), tajeer_contract_no=row.tajeer_contract_no,
                  status=row.status, pickup_odometer_km=row.pickup_odometer_km,
                  pickup_fuel_eighths=row.pickup_fuel_eighths, odometer_km=row.odometer_km, fuel_eighths=row.fuel_eighths,
                  received_at=row.received_at)


def create_rental(renter_id: str, req: BookingRequest, insurance_type: InsuranceType) -> Rental:
    """Insert the booking as requested, total = days x the car's daily rate.
    insurance_type comes from the office's policy terms at booking time (the gateway reads them)."""
    if req.start_at.tzinfo is None or req.end_at.tzinfo is None:
        raise Conflict("invalid_dates", "start_at and end_at need a timezone")
    if req.end_at <= req.start_at:
        raise Conflict("invalid_dates", "end_at must be after start_at")
    with session() as s:
        renter = _get(s, UserRow, renter_id, "user")
        if renter.role != Role.renter.value:
            raise Conflict("not_a_renter", "only renter accounts can book")
        # TGA 4801 Art. 47 (and Art. 39): the renter's licence is valid for the whole rental before booking.
        expiry = req.licence_expiry or renter.licence_expiry
        if expiry is None:
            raise Conflict("licence_required", "enter your driving licence expiry date")
        if expiry < req.end_at.astimezone(RIYADH).date():
            raise Conflict("licence_expired", "the driving licence expires before the return date")
        if req.licence_expiry:
            renter.licence_expiry = req.licence_expiry
        car = _get(s, CarRow, req.car_id, "car")
        if car.status in HIDDEN_FROM_RENTERS:
            raise Conflict("car_unavailable", "the car is in maintenance or waiting for the office's review")
        if _overlapping(s, req.start_at, req.end_at, [car.car_id]):
            raise Conflict("car_unavailable", "the car is booked for these dates")
        row = RentalRow(rental_id=_next_id(s, RentalRow, f"rental-{req.start_at.year}", f"R-{req.start_at.year}-{{:04d}}"),
                        company_id=car.company_id, car_id=car.car_id, renter_id=renter_id,
                        insurance_type=insurance_type.value, start_at=req.start_at, end_at=req.end_at,
                        total_sar=car.daily_rate_sar * rental_days(req.start_at, req.end_at),
                        status=RentalStatus.requested.value, created_at=datetime.now(timezone.utc))
        s.add(row)
        s.flush()
        _audit(s, "rental_requested", renter_id, {"rental_id": row.rental_id, "car_id": car.car_id})
        return _rental(s, row)


def get_rental(rental_id: str) -> Rental:
    with session() as s:
        return _rental(s, _get(s, RentalRow, rental_id, "rental"))


def renter_rentals(renter_id: str) -> list[Rental]:
    with session() as s:
        rows = s.scalars(select(RentalRow).where(RentalRow.renter_id == renter_id).order_by(RentalRow.start_at.desc()))
        return [_rental(s, r) for r in rows]


def company_rentals(company_id: str, status: RentalStatus | None = None) -> list[Rental]:
    with session() as s:
        q = select(RentalRow).where(RentalRow.company_id == company_id)
        if status is not None:
            q = q.where(RentalRow.status == status.value)
        return [_rental(s, r) for r in s.scalars(q.order_by(RentalRow.start_at))]


def _move(s: Session, row: RentalRow, status: RentalStatus, actor_id: str | None = None) -> None:
    lifecycle.move_rental(RentalStatus(row.status), status)
    _audit(s, "rental_status", actor_id, {"rental_id": row.rental_id, "from": row.status, "to": status.value})
    row.status = status.value


def check_pickup_day(start_at: datetime, now: datetime | None = None) -> None:
    """The car is picked up from the booking's start day (Riyadh), not before: seen in testing, a booking for next
    month could be picked up (photos, readings, active) today."""
    now = now or datetime.now(timezone.utc)
    if now.astimezone(RIYADH).date() < start_at.astimezone(RIYADH).date():
        raise Conflict("too_early_for_pickup", f"pickup opens on {start_at.astimezone(RIYADH):%Y-%m-%d}")


def acknowledge_pickup(rental_id: str, req: PickupRequest) -> Rental:
    """contracted -> active with the car's odometer and fuel at pickup (TGA: both are part of the contract).
    Extra km and missing fuel at return are measured from these readings."""
    with session() as s:
        row = _get(s, RentalRow, rental_id, "rental")
        check_pickup_day(row.start_at)
        _move(s, row, RentalStatus.active, row.renter_id)
        row.pickup_odometer_km, row.pickup_fuel_eighths = req.odometer_km, req.fuel_eighths
        s.get(CarRow, row.car_id).status = CarStatus.rented.value
        return _rental(s, row)


def set_rental_status(rental_id: str, status: RentalStatus) -> Rental:
    """Uses lifecycle.move_rental, so only allowed moves are stored. active -> the car is rented."""
    with session() as s:
        row = _get(s, RentalRow, rental_id, "rental")
        _move(s, row, status)
        if status is RentalStatus.active:
            s.get(CarRow, row.car_id).status = CarStatus.rented.value
        return _rental(s, row)


def accept_rental(rental_id: str) -> Rental:
    """requested -> contracted: integrations.tajeer.create_contract, store tajeer_contract_no."""
    with session() as s:
        row = _get(s, RentalRow, rental_id, "rental")
        _move(s, row, RentalStatus.contracted)
        row.tajeer_contract_no = tajeer.create_contract(rental_id).contract_no
        return _rental(s, row)


def _refund_booking(s: Session, rental_id: str, actor_id: str | None) -> None:
    paid = s.scalars(select(PaymentRow).where(PaymentRow.rental_id == rental_id,
                                              PaymentRow.purpose == PaymentPurpose.booking.value,
                                              PaymentRow.status == PaymentStatus.paid.value))
    for p in paid:
        payment.refund(p.provider_ref, float(p.amount_sar))
        p.status = PaymentStatus.refunded.value
        _audit(s, "payment_refunded", actor_id, {"payment_id": p.payment_id, "rental_id": rental_id})


def reject_rental(rental_id: str) -> Rental:
    """requested -> rejected: integrations.payment.refund for the booking payment."""
    with session() as s:
        row = _get(s, RentalRow, rental_id, "rental")
        _move(s, row, RentalStatus.rejected)
        _refund_booking(s, rental_id, None)
        return _rental(s, row)


def cancel_rental(rental_id: str) -> Rental:
    """requested -> cancelled by the renter before the office accepted: full refund (TGA: a booking that is cancelled
    or not carried out is refunded). After the office accepts, a cancellation goes through the office."""
    with session() as s:
        row = _get(s, RentalRow, rental_id, "rental")
        if row.status != RentalStatus.requested.value:  # after acceptance only the office cancels
            raise lifecycle.InvalidTransition(f"the renter can cancel a requested booking, not a {row.status} one")
        _move(s, row, RentalStatus.cancelled, row.renter_id)
        _refund_booking(s, rental_id, row.renter_id)
        return _rental(s, row)


def office_cancel_rental(rental_id: str, office_user_id: str | None, reason: str) -> Rental:
    """contracted -> cancelled by the office before pickup (the car is not available, the renter did not come...):
    the booking payment is refunded and the Tajeer contract closed (TGA: a booking not carried out is refunded)."""
    with session() as s:
        row = _get(s, RentalRow, rental_id, "rental")
        _move(s, row, RentalStatus.cancelled, office_user_id)
        _refund_booking(s, rental_id, office_user_id)
        if row.tajeer_contract_no:
            tajeer.close_contract(row.tajeer_contract_no)
        _audit(s, "rental_cancelled_by_office", office_user_id, {"rental_id": rental_id, "reason": reason})
        return _rental(s, row)


def renter_licence(user_id: str) -> date | None:
    with session() as s:
        return _get(s, UserRow, user_id, "user").licence_expiry


def save_return_readings(rental_id: str, req: ReturnRequest) -> Rental:
    """Renter finished the 8 return photos: store odometer and fuel. Status stays active until the office receives."""
    with session() as s:
        row = _get(s, RentalRow, rental_id, "rental")
        if row.status != RentalStatus.active.value:
            raise lifecycle.InvalidTransition(f"return readings need an active rental, not {row.status}")
        row.odometer_km, row.fuel_eighths = req.odometer_km, req.fuel_eighths
        return _rental(s, row)


def dashboard(company_id: str, day: datetime) -> OfficeDashboard:
    """Pickups and returns of the day, requests, returned rentals waiting for review, fleet counts."""
    local = (day if day.tzinfo else day.replace(tzinfo=RIYADH)).astimezone(RIYADH)
    start = local.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1)
    with session() as s:
        _get(s, CompanyRow, company_id, "company")
        rows = list(s.scalars(select(RentalRow).where(RentalRow.company_id == company_id).order_by(RentalRow.start_at)))

        def pick(status: RentalStatus, field: str | None = None) -> list[Rental]:
            return [_rental(s, r) for r in rows
                    if r.status == status.value and (field is None or start <= getattr(r, field) < end)]

        from app import extensions  # noqa: PLC0415 — extensions imports db

        counts = dict(s.execute(select(CarRow.status, func.count()).where(CarRow.company_id == company_id)
                                .group_by(CarRow.status)).all())
        return OfficeDashboard(company_id=company_id, date=start, pickups_today=pick(RentalStatus.contracted, "start_at"),
                               # due today, or already sent back by the renter (an early return)
                               returns_today=[_rental(s, r) for r in rows if r.status == RentalStatus.active.value
                                              and (start <= r.end_at < end or r.odometer_km is not None)],
                               requests=pick(RentalStatus.requested),
                               awaiting_review=pick(RentalStatus.returned), fleet=FleetCounts(**counts),
                               extensions=extensions.pending_for_company(company_id))


def company_income(company_id: str, since: datetime) -> dict:
    """Payments the office's renters made since a date (test payments): bookings, extensions and return reports.
    A refunded payment is not counted (refunded_sar says how much was given back). Summed here from the payment rows:
    the dashboard and the agent show this same figure, and neither adds money itself."""
    with session() as s:
        rows = s.execute(select(PaymentRow.purpose, PaymentRow.status, func.sum(PaymentRow.amount_sar), func.count())
                         .join(RentalRow, RentalRow.rental_id == PaymentRow.rental_id)
                         .where(RentalRow.company_id == company_id, PaymentRow.created_at >= since)
                         .group_by(PaymentRow.purpose, PaymentRow.status)).all()
    paid = {p: float(a or 0) for p, st, a, _ in rows if st == "paid"}
    return {"since": since.isoformat(), "bookings_paid_sar": round(paid.get("booking", 0.0), 2),
            "extensions_paid_sar": round(paid.get("extension", 0.0), 2),
            "return_reports_paid_sar": round(paid.get("return_report", 0.0), 2),
            "refunded_sar": round(sum(float(a or 0) for _, st, a, _ in rows if st == "refunded"), 2),
            "total_paid_sar": round(sum(paid.values()), 2),
            "payments": sum(n for _, st, _, n in rows if st == "paid")}
