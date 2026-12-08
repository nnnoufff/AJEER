"""Database tables — Member 4. SQLAlchemy 2.0, PostgreSQL in Docker, SQLite in tests.

Status columns store the contract enum values (ajeer_contracts). Money is NUMERIC(10, 2).
Car availability for dates is not stored: it is computed from rentals (bookings).
"""

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import JSON, Date, DateTime, ForeignKey, Index, Integer, LargeBinary, Numeric, String, Text, TypeDecorator
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class UTCDateTime(TypeDecorator):
    """Stored in UTC, returned timezone-aware. SQLite keeps no timezone, so naive values read back as UTC."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("datetimes must be timezone-aware")
        return value.astimezone(timezone.utc)

    def process_result_value(self, value: datetime | None, dialect):
        if value is None:
            return None
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


Money = Numeric(10, 2)


class Base(DeclarativeBase):
    pass


class CompanyRow(Base):
    __tablename__ = "companies"
    company_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    city: Mapped[str] = mapped_column(String(100))
    address: Mapped[str] = mapped_column(String(300), default="")


class UserRow(Base):
    __tablename__ = "users"
    user_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    role: Mapped[str] = mapped_column(String(16))  # Role: renter | office
    name: Mapped[str] = mapped_column(String(200))
    phone: Mapped[str] = mapped_column(String(32))
    company_id: Mapped[str | None] = mapped_column(ForeignKey("companies.company_id"))  # office users only
    password_hash: Mapped[str | None] = mapped_column(String(200))  # auth.hash_password (PBKDF2), never the password
    licence_expiry: Mapped[date | None] = mapped_column(Date)  # renters: checked before every booking (TGA 4801 Art. 47)
    __table_args__ = (Index("ux_users_phone_role", "phone", "role", unique=True),)


class CarRow(Base):
    __tablename__ = "cars"
    car_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.company_id"), index=True)
    make: Mapped[str] = mapped_column(String(64))
    model: Mapped[str] = mapped_column(String(64))
    year: Mapped[int] = mapped_column(Integer)
    plate: Mapped[str] = mapped_column(String(32), unique=True)
    category: Mapped[str] = mapped_column(String(16))  # CarCategory
    seats: Mapped[int] = mapped_column(Integer)
    daily_rate_sar: Mapped[Decimal] = mapped_column(Money)
    status: Mapped[str] = mapped_column(String(16), default="available")  # CarStatus
    tank_liters: Mapped[int | None] = mapped_column(Integer)  # missing fuel is charged per eighth of the tank
    photo_urls: Mapped[list | None] = mapped_column(JSON)  # office-uploaded photos (storage.save_car_photo)


class RentalRow(Base):
    """A booking. The insurance type is copied from the office's policy when booking (the contract snapshot)."""

    __tablename__ = "rentals"
    rental_id: Mapped[str] = mapped_column(String(24), primary_key=True)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.company_id"), index=True)
    car_id: Mapped[str] = mapped_column(ForeignKey("cars.car_id"), index=True)
    renter_id: Mapped[str] = mapped_column(ForeignKey("users.user_id"), index=True)
    insurance_type: Mapped[str] = mapped_column(String(16))  # InsuranceType
    start_at: Mapped[datetime] = mapped_column(UTCDateTime)
    end_at: Mapped[datetime] = mapped_column(UTCDateTime)
    total_sar: Mapped[Decimal] = mapped_column(Money)
    tajeer_contract_no: Mapped[str | None] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default="requested")  # RentalStatus
    pickup_odometer_km: Mapped[int | None] = mapped_column(Integer)
    pickup_fuel_eighths: Mapped[int | None] = mapped_column(Integer)
    odometer_km: Mapped[int | None] = mapped_column(Integer)
    fuel_eighths: Mapped[int | None] = mapped_column(Integer)
    received_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)


class PhotoRow(Base):
    """Write-once: a row is never updated except its verification status."""

    __tablename__ = "photos"
    photo_id: Mapped[str] = mapped_column(String(24), primary_key=True)
    rental_id: Mapped[str] = mapped_column(ForeignKey("rentals.rental_id"), index=True)
    stage: Mapped[str] = mapped_column(String(16))  # PhotoStage
    view: Mapped[str] = mapped_column(String(32))  # View
    url: Mapped[str] = mapped_column(String(300))
    sha256: Mapped[str] = mapped_column(String(64))
    taken_at: Mapped[datetime] = mapped_column(UTCDateTime)
    lat: Mapped[float | None]  # None: the renter did not share the location
    lng: Mapped[float | None]
    device_id: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="verified")  # PhotoStatus


class ReturnReportRow(Base):
    __tablename__ = "return_reports"
    report_id: Mapped[str] = mapped_column(String(24), primary_key=True)
    rental_id: Mapped[str] = mapped_column(ForeignKey("rentals.rental_id"), unique=True)
    status: Mapped[str] = mapped_column(String(32))  # ReportStatus
    fees: Mapped[list] = mapped_column(JSON, default=list)  # list[FeeResponse]
    renter_total_sar: Mapped[Decimal] = mapped_column(Money, default=0)
    approved_by: Mapped[str | None] = mapped_column(ForeignKey("users.user_id"))
    dispute_reason: Mapped[str | None] = mapped_column(Text)


class ReportDamageRow(Base):
    __tablename__ = "report_damages"
    report_id: Mapped[str] = mapped_column(ForeignKey("return_reports.report_id"), primary_key=True)
    damage_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    damage: Mapped[dict] = mapped_column(JSON)  # vision.Damage
    status: Mapped[str] = mapped_column(String(32))  # DamageStatus
    photo_status: Mapped[str] = mapped_column(String(16), default="verified")
    repair_cost_sar: Mapped[Decimal | None] = mapped_column(Money)  # entered by the office
    decision: Mapped[dict | None] = mapped_column(JSON)  # decision.DecideResponse


class PaymentRow(Base):
    __tablename__ = "payments"
    payment_id: Mapped[str] = mapped_column(String(24), primary_key=True)
    rental_id: Mapped[str] = mapped_column(ForeignKey("rentals.rental_id"), index=True)
    purpose: Mapped[str] = mapped_column(String(16))  # PaymentPurpose
    amount_sar: Mapped[Decimal] = mapped_column(Money)
    status: Mapped[str] = mapped_column(String(16))  # PaymentStatus
    provider_ref: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    extension_id: Mapped[str | None] = mapped_column(String(24))  # purpose extension: the request it paid for


class ExtensionRow(Base):
    """An extension request (TGA 4801 Art. 34): paid when sent, applied when the office approves."""

    __tablename__ = "extensions"
    extension_id: Mapped[str] = mapped_column(String(24), primary_key=True)
    rental_id: Mapped[str] = mapped_column(ForeignKey("rentals.rental_id"), index=True)
    days: Mapped[int] = mapped_column(Integer)
    current_end_at: Mapped[datetime] = mapped_column(UTCDateTime)
    new_end_at: Mapped[datetime] = mapped_column(UTCDateTime)
    amount_sar: Mapped[Decimal] = mapped_column(Money)
    breakdown: Mapped[list] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(16))  # ExtensionStatus
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)


class AuditRow(Base):
    """Append-only. Never updated or deleted by the app."""

    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = mapped_column(UTCDateTime)
    event: Mapped[str] = mapped_column(String(64))
    actor_id: Mapped[str | None] = mapped_column(String(16))
    details: Mapped[dict] = mapped_column(JSON, default=dict)


class PhotoBlobRow(Base):
    """A copy of each stored photo's bytes, kept only when PHOTO_DB_COPY=true (hosts whose disk is wiped on restart,
    such as a Hugging Face Space). The file on disk stays the working copy; a missing file is restored from here."""

    __tablename__ = "photo_blobs"
    url: Mapped[str] = mapped_column(String(200), primary_key=True)
    data: Mapped[bytes] = mapped_column(LargeBinary)


class OfficeTermsRow(Base):
    """What the office entered itself in its terms form (no policy document needed). Overrides the uploaded policy for
    these fields; an office with neither gets the TGA regulation's minimum (app/terms.py)."""

    __tablename__ = "office_terms"
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.company_id"), primary_key=True)
    insurance_type: Mapped[str | None] = mapped_column(String(16))  # InsuranceType
    deductible_sar: Mapped[Decimal | None] = mapped_column(Money)
    min_driver_age: Mapped[int | None] = mapped_column(Integer)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime)
    updated_by: Mapped[str | None] = mapped_column(String(16))


class CounterRow(Base):
    """Sequence numbers for readable ids (R-2026-0001, CAR-0001, ...), portable across PostgreSQL and SQLite."""

    __tablename__ = "counters"
    name: Mapped[str] = mapped_column(String(32), primary_key=True)
    value: Mapped[int] = mapped_column(Integer, default=0)


class CarServiceRow(Base):
    """The odometer reading when an item of a car (oil) was last serviced. One row per car and item."""

    __tablename__ = "car_services"
    car_id: Mapped[str] = mapped_column(ForeignKey("cars.car_id"), primary_key=True)
    item: Mapped[str] = mapped_column(String(16), primary_key=True)  # MaintenanceItem
    odometer_km: Mapped[int] = mapped_column(Integer)
    at: Mapped[datetime] = mapped_column(UTCDateTime)
