"""Contracts for backend/gateway (Member 4).

AJEER is a marketplace: many rental offices (company_id), each with its own cars and its own policy.
Two account types: renter and office. The gateway is the only service the pages call for accounts,
cars, bookings, photos, return reports, payments and chat.
External integrations (Tajeer contracts, payment provider) live in the gateway and are MOCKED.
"""

from datetime import date, datetime
from enum import Enum

from pydantic import BaseModel, Field

from .common import Car, CarCategory, CarStatus, Clause, Company, InsuranceType, View
from .decision import CarOffer, DecideResponse, FeeResponse, SearchFilters
from .vision import Damage

# Car, CarStatus, CarCategory and Company live in common.py (shared with decision).


# ---------- Accounts ----------

class Role(str, Enum):
    renter = "renter"
    office = "office"  # staff of one rental office (company_id)


# POST /auth/signup
class SignupRequest(BaseModel):
    role: Role
    name: str
    phone: str
    password: str = Field(min_length=6)  # MVP: phone + password (OTP later)
    company_name: str | None = None  # office only: creates the Company
    city: str | None = None  # office only


# POST /auth/login  (phone + password; role = which portal the user logs in from)
# Other routes send the returned token as "Authorization: Bearer <token>".
class LoginRequest(BaseModel):
    phone: str
    password: str
    role: Role = Role.renter


class LoginResponse(BaseModel):
    token: str
    role: Role
    user_id: str
    name: str
    company_id: str | None = None  # set for office accounts


# GET /companies
class CompaniesResponse(BaseModel):
    companies: list[Company]


# GET /companies/{company_id}/cars   (office fleet)
# POST /companies/{company_id}/cars  (office adds a car, body Car) -> Car
# POST /cars/{car_id}/status         (office, CarStatusRequest)  -> Car
class CarsResponse(BaseModel):
    cars: list[Car]


class CarStatusRequest(BaseModel):
    status: CarStatus


# GET /cars/search?start_at=&end_at=&city=&category=&max_daily_rate_sar=  -> decision.CarSearchResponse
# The gateway loads cars, bookings and each office's terms, then calls decision /search.


# ---------- Rentals (bookings) ----------

class RentalStatus(str, Enum):
    requested = "requested"  # renter booked and paid; waiting for the office
    rejected = "rejected"  # office rejected; the booking payment is refunded
    cancelled = "cancelled"  # renter cancelled before acceptance, or the office cancelled before pickup; refunded
    contracted = "contracted"  # office accepted; Tajeer contract created (mocked)
    active = "active"  # renter acknowledged the pickup report
    returned = "returned"  # office received the car; return report is being reviewed
    closed = "closed"  # return report closed and Tajeer contract closed (mocked)


# POST /rentals  (renter) -> Rental (requested)
class BookingRequest(BaseModel):
    car_id: str
    start_at: datetime
    end_at: datetime
    # TGA regulation 4801, Art. 47 and 39: the renter's licence is checked before booking. Needed once per renter
    # (stored); refused when it expires before the return date.
    licence_expiry: date | None = None


# GET /rentals/{rental_id}
# GET /me/rentals                                 (renter)  -> RentalsResponse
# GET /companies/{company_id}/rentals?status=     (office)  -> RentalsResponse
# POST /rentals/{rental_id}/accept                (office)  -> Rental (requested -> contracted, Tajeer contract)
# POST /rentals/{rental_id}/reject                (office)  -> Rental (requested -> rejected, refund)
# POST /rentals/{rental_id}/cancel               (renter)  -> Rental (requested -> cancelled, refund)
# POST /rentals/{rental_id}/pickup/acknowledge    (renter, PickupRequest) -> Rental (contracted -> active)
class Rental(BaseModel):
    rental_id: str
    company_id: str
    company_name: str
    car_id: str
    renter_id: str
    renter_name: str
    car_make: str
    car_model: str
    car_year: int
    plate: str
    insurance_type: InsuranceType
    start_at: datetime
    end_at: datetime
    total_sar: float  # days x daily rate, paid at booking
    tajeer_contract_no: str | None = None  # set when the office accepts
    status: RentalStatus = RentalStatus.requested
    pickup_odometer_km: int | None = None  # at pickup (TGA contract item): extra km = return - pickup
    pickup_fuel_eighths: int | None = Field(default=None, ge=0, le=8)  # at pickup: missing fuel = pickup - return
    odometer_km: int | None = None  # at return, entered by the renter, checked by the office
    fuel_eighths: int | None = Field(default=None, ge=0, le=8)  # at return
    received_at: datetime | None = None  # when the office received the car (late fees count from end_at)


class RentalsResponse(BaseModel):
    rentals: list[Rental]


# POST /rentals/{rental_id}/pickup/acknowledge: the renter acknowledges the pickup report with the car's readings.
class PickupRequest(BaseModel):
    odometer_km: int = Field(ge=0)
    fuel_eighths: int = Field(ge=0, le=8)


# POST /rentals/{rental_id}/return   (renter, after the 8 return photos) -> Rental (still active)
class ReturnRequest(BaseModel):
    odometer_km: int = Field(ge=0)
    fuel_eighths: int = Field(ge=0, le=8)


# POST /rentals/{rental_id}/receive  (office: "استلمت السيارة") -> ReturnReport
# Sets received_at, rental -> returned, car -> awaiting_review, runs vision /compare and builds the report.


# ---------- Renter reputation (the office sees it when a booking request arrives) ----------

class ReputationLevel(str, Enum):
    new = "new"  # fewer than 2 completed rentals: not enough history, never a bad sign
    trusted = "trusted"
    watch = "watch"  # repeated problems: the office should look closer before accepting


# GET /companies/{company_id}/renters/{renter_id}/reputation   (office, only for a renter who booked with it)
# Facts only, counted over ALL the renter's completed rentals (no other company is named). The page words them.
class RenterReputation(BaseModel):
    renter_id: str
    level: ReputationLevel
    completed_rentals: int  # returned or closed
    late_returns: int  # rentals received more than the grace period after end_at
    damaged_rentals: int  # rentals with a damage the office confirmed (charged to the renter)
    fee_rentals: int  # rentals with a late-return, fuel or extra-km fee on the report
    cancellations: int  # cancelled by the renter (the app has no renter cancellation yet: always 0)


# GET /companies/{company_id}/rentals/{rental_id}/deposit  (office) -> DepositSuggestion
# A suggested security deposit for a booking request: the car class's base amount, moved by the renter's reputation level.
# Advice only: the MVP holds no deposit (roadmap), and the office decides the amount.
class DepositSuggestion(BaseModel):
    rental_id: str
    renter_id: str
    category: CarCategory
    level: ReputationLevel
    base_sar: int
    adjustment_pct: int  # negative for a trusted renter, positive for one who needs attention
    adjustment_sar: int
    suggested_sar: int
    min_sar: int  # slider range for the office
    max_sar: int


# ---------- Predictive maintenance ----------
# GET /companies/{company_id}/maintenance  (office) -> MaintenanceResponse
# POST /cars/{car_id}/service  (office) -> CarMaintenance, records the odometer at the last oil change.
# An estimate from the odometer readings at return and the last oil change: when the next one falls due at the car's daily use,
# and whether it falls due during an upcoming booking. It forecasts; it does not replace the manufacturer's manual.
class MaintenanceItem(str, Enum):
    """Only the oil change has a manufacturer's interval in km. Brakes and tires are inspected by condition, not by distance."""

    oil = "oil"


class MaintenanceStatus(str, Enum):
    critical = "critical"  # due within a week, or already past the limit
    soon = "soon"  # due within a month
    ok = "ok"
    unknown = "unknown"  # no service record or no odometer reading yet


class MaintenanceDue(BaseModel):
    item: MaintenanceItem
    interval_km: int
    interval_confirmed: bool = False  # True: the figure comes from the manufacturer or its regional dealer; False: a conservative estimate
    km_since_service: int | None = None
    remaining_km: int | None = None
    days_left: int | None = None
    status: MaintenanceStatus


class MaintenanceConflict(BaseModel):
    """An upcoming booking that would pass the limit of an item."""

    rental_id: str
    item: MaintenanceItem
    starts_in_days: int
    expected_km: int  # driven during the booking
    estimated: bool  # True: booked by the day, the distance is the car's average use; False: a km package


class CarMaintenance(BaseModel):
    car_id: str
    make: str
    model: str
    current_km: int | None = None  # latest odometer reading at a return
    daily_km: int
    daily_km_estimated: bool  # True: fewer than two readings in the last 30 days, a default is used
    status: MaintenanceStatus  # the worst of the items
    items: list[MaintenanceDue]
    conflict: MaintenanceConflict | None = None


class MaintenanceResponse(BaseModel):
    cars: list[CarMaintenance]


class ServiceRecordRequest(BaseModel):
    item: MaintenanceItem
    odometer_km: int = Field(ge=0)  # the car's odometer when the item was serviced


# ---------- Photos ----------

class PhotoStage(str, Enum):
    pickup = "pickup"
    return_ = "return"
    incident = "incident"  # photo the renter sends in Ask AJEER during the rental (informational only)


class PhotoStatus(str, Enum):
    verified = "verified"  # stored hash matches the file
    tampered = "tampered"  # hash mismatch: logged in the audit log and excluded from charging


# POST /rentals/{rental_id}/photos  (multipart: stage, view, taken_at, lat, lng, device_id, photo)
# Pickup and return use the same 8 guided views (common.View).
class PhotoRecord(BaseModel):
    photo_id: str
    rental_id: str
    stage: PhotoStage
    view: View
    url: str  # path under the shared /data volume
    sha256: str
    taken_at: datetime
    # Where the photo was taken, when the browser gives it. Optional: a renter who does not share the location can
    # still photograph the car (the time, device and sha256 still document the photo).
    lat: float | None = None
    lng: float | None = None
    device_id: str
    locked: bool = True
    status: PhotoStatus = PhotoStatus.verified


# ---------- Return report ----------

class ReportStatus(str, Enum):
    awaiting_office_review = "awaiting_office_review"  # office confirms damages and enters repair costs
    awaiting_renter = "awaiting_renter"  # office approved; renter accepts (and pays) or disputes
    disputed = "disputed"  # renter disputed; the office handles it outside the app (MVP)
    closed = "closed"  # renter paid, or nothing to charge, or the dispute was settled


class DamageStatus(str, Enum):
    new = "new"  # found at return, not at pickup, high confidence
    pre_existing = "pre_existing"  # already at pickup: never charged
    needs_confirmation = "needs_confirmation"  # low confidence: never charged until the office confirms
    confirmed = "confirmed"  # the office confirmed it is new
    rejected = "rejected"  # the office rejected it: never charged


class ReportDamage(BaseModel):
    damage: Damage
    status: DamageStatus
    photo_status: PhotoStatus = PhotoStatus.verified  # tampered -> excluded from charging
    repair_cost_sar: float | None = Field(default=None, ge=0)  # entered by the office (invoice or workshop quote)
    decision: DecideResponse | None = None  # only for chargeable damages (new / confirmed, verified photo)


# GET  /rentals/{rental_id}/report                         -> ReturnReport
# POST /reports/{report_id}/damages/{damage_id}/review     (office, ReviewDamageRequest) -> ReturnReport
# POST /reports/{report_id}/approve                        (office) -> awaiting_renter, or closed when the total is 0
# POST /reports/{report_id}/dispute                        (renter, DisputeRequest) -> disputed
# Renter accepts by paying: POST /payments with purpose return_report -> report closed, rental closed.
class ReturnReport(BaseModel):
    report_id: str
    rental_id: str
    status: ReportStatus
    damages: list[ReportDamage]
    fees: list[FeeResponse] = []  # late return, fuel, extra km — all from the office's policy
    renter_total_sar: float = 0  # chargeable damages + fees
    approved_by: str | None = None
    dispute_reason: str | None = None


class ReviewDamageRequest(BaseModel):
    confirmed: bool  # True -> confirmed, False -> rejected
    repair_cost_sar: float | None = Field(default=None, ge=0)  # required when confirmed


class DisputeRequest(BaseModel):
    reason: str


# ---------- Payments (mocked provider) ----------

class PaymentPurpose(str, Enum):
    booking = "booking"  # rental total, at booking
    return_report = "return_report"  # the return report total
    extension = "extension"  # extra days, paid with the extension request; refunded if the office rejects it


# ---------- Extensions (TGA 4801, Art. 34: extended at the renter's request, after the office approves) ----------

class ExtensionStatus(str, Enum):
    pending = "pending"  # paid, waiting for the office
    approved = "approved"  # the rental's end date moved
    rejected = "rejected"  # refunded
    cancelled = "cancelled"  # renter withdrew it before the office answered; refunded


# POST /rentals/{rental_id}/extensions          (renter, ExtensionRequest) -> Extension (pending, paid)
# GET  /rentals/{rental_id}/extensions          (renter or office) -> ExtensionsResponse
# POST /extensions/{extension_id}/approve       (office) -> Extension
# POST /extensions/{extension_id}/reject        (office) -> Extension, refunded
# POST /extensions/{extension_id}/cancel        (renter) -> Extension, refunded
class ExtensionRequest(BaseModel):
    days: int = Field(ge=1, le=30)


class Extension(BaseModel):
    extension_id: str
    rental_id: str
    days: int
    current_end_at: datetime
    new_end_at: datetime
    amount_sar: float  # decision /fees (extend), never the request
    breakdown: list[str] = []
    status: ExtensionStatus
    created_at: datetime


class ExtensionsResponse(BaseModel):
    extensions: list[Extension]


# POST /rentals/{rental_id}/office-cancel  (office, OfficeCancelRequest) -> Rental (cancelled, refunded)
# Only before pickup (contracted): TGA 4801 Art. 47, a booking not carried out is refunded.
class OfficeCancelRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


class PaymentStatus(str, Enum):
    pending = "pending"
    paid = "paid"
    failed = "failed"
    refunded = "refunded"  # booking rejected by the office


# POST /payments  (renter, PaymentRequest) -> Payment
# POST /payments/{payment_id}/refund  (office rejects a booking) -> Payment
class PaymentRequest(BaseModel):
    rental_id: str
    purpose: PaymentPurpose


class Payment(BaseModel):
    payment_id: str
    rental_id: str
    purpose: PaymentPurpose
    amount_sar: float
    status: PaymentStatus
    provider_ref: str  # mocked provider reference


# ---------- Office dashboard ----------

class FleetCounts(BaseModel):
    available: int = 0
    rented: int = 0
    awaiting_review: int = 0
    maintenance: int = 0


# GET /companies/{company_id}/dashboard  (office)
class OfficeDashboard(BaseModel):
    company_id: str
    date: datetime
    pickups_today: list[Rental]  # contracted, start today: cars leaving
    returns_today: list[Rental]  # active, end today: cars coming back
    requests: list[Rental]  # requested: accept or reject
    awaiting_review: list[Rental]  # returned: return report waiting for the office
    extensions: list[Extension] = []  # pending extension requests waiting for the office
    fleet: FleetCounts


# ---------- Ask AJEER ----------

# POST /chat
# No company, no rental: marketplace search across offices (budget, dates, category) + general questions.
# company_id only: answers from that office's policy.
# rental_id (+ company_id): answers from the rental's contract and policy.
# A scratch photo (photo_url) during a rental gets the contract cap and the cited clause. It never opens a report.
# The agent never books: it returns offers and a booking draft; the renter presses confirm (POST /rentals).
class ChatRequest(BaseModel):
    company_id: str | None = None
    rental_id: str | None = None
    message: str
    photo_url: str | None = None  # PhotoRecord.url of a photo uploaded with stage="incident"


class BookingDraft(BaseModel):
    car_id: str
    company_name: str
    start_at: datetime
    end_at: datetime
    total_sar: float


class ChatResponse(BaseModel):
    answer: str
    clauses: list[Clause] = []  # every policy answer cites a clause or sets needs_staff
    tools_used: list[str]
    offers: list[CarOffer] = []  # cars found by search_cars
    booking_draft: BookingDraft | None = None  # shown with a confirm button; never booked by the agent
    needs_staff: bool = False
    # The filters search_cars ran with (dates, category, daily budget), so "see all results" opens the same search.
    search: SearchFilters | None = None
