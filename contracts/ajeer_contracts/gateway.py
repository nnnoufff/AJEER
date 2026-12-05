"""Contracts for backend/gateway (Member 4).

The gateway is the only service the renter-facing pages need for rentals, claims and chat.
It also owns every external integration (Najm, Taqdeer, Tajeer), all mocked with fixed responses.
"""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field

from .common import Clause, InsuranceType, View
from .decision import DecideResponse, Fault
from .vision import Damage


class Role(str, Enum):
    staff = "staff"
    renter = "renter"


# POST /auth/login
class LoginRequest(BaseModel):
    phone: str
    otp: str


class LoginResponse(BaseModel):
    token: str
    role: Role
    user_id: str


# ---------- Cars ----------

class CarStatus(str, Enum):
    """Stored on the car. Availability for given dates is NOT a status: it is computed from bookings."""

    available = "available"
    rented = "rented"
    maintenance = "maintenance"


class CarCategory(str, Enum):
    sedan = "sedan"
    suv = "suv"
    family = "family"


class Car(BaseModel):
    car_id: str
    branch_id: str
    make: str
    model: str
    year: int
    plate: str
    category: CarCategory
    seats: int
    daily_rate_sar: float
    status: CarStatus = CarStatus.available


# GET /cars?company_id=&start_at=&end_at=&category=
# Cars not in maintenance with no booking overlapping [start_at, end_at].
# Empty category match -> alternatives: same category first, then lowest price, then nearest branch.
class CarsResponse(BaseModel):
    cars: list[Car]
    alternatives: bool = False  # True when the requested category had no match and these are alternatives


# ---------- Rentals ----------

class RentalStatus(str, Enum):
    contracted = "contracted"  # Tajeer contract number confirmed
    active = "active"  # renter acknowledged the pickup report
    returned = "returned"  # return inspection done
    closed = "closed"  # contract closed in Tajeer (mocked), then closed here


# POST /rentals (books the car, creates the Tajeer contract), GET /rentals/{rental_id}
class Rental(BaseModel):
    rental_id: str
    company_id: str
    branch_id: str
    car_id: str
    renter_id: str
    car_make: str
    car_model: str
    car_year: int
    plate: str
    insurance_type: InsuranceType
    start_at: datetime
    end_at: datetime
    tajeer_contract_no: str | None = None  # set by the Tajeer adapter when the rental is booked
    status: RentalStatus = RentalStatus.contracted


# POST /rentals/{rental_id}/pickup/acknowledge  (renter)  -> Rental (contracted -> active)
# POST /rentals/{rental_id}/close               (staff)   -> Rental (returned -> closed, via Tajeer)


# ---------- Photos ----------

class PhotoStage(str, Enum):
    pickup = "pickup"
    return_ = "return"
    incident = "incident"  # photo the renter sends in Ask AJEER during the rental (informational only)


class PhotoStatus(str, Enum):
    verified = "verified"  # stored hash matches the file
    tampered = "tampered"  # hash mismatch: logged in the audit log and excluded from charging


# POST /rentals/{rental_id}/photos  (multipart: stage, view, taken_at, lat, lng, device_id, photo)
class PhotoRecord(BaseModel):
    photo_id: str
    rental_id: str
    stage: PhotoStage
    view: View
    url: str  # path under the shared /data volume
    sha256: str
    taken_at: datetime
    lat: float
    lng: float
    device_id: str
    locked: bool = True
    status: PhotoStatus = PhotoStatus.verified


# ---------- Claims ----------

class ClaimStatus(str, Enum):
    awaiting_najm = "awaiting_najm"  # traffic accident: waiting for the Najm report (fault %)
    awaiting_taqdeer = "awaiting_taqdeer"  # waiting for the Taqdeer amount
    awaiting_staff_review = "awaiting_staff_review"  # amounts ready, staff must check them
    staff_approved = "staff_approved"  # staff confirmed the amounts; renter can accept or dispute
    disputed = "disputed"  # renter disputed; staff handles it outside the app
    closed = "closed"  # renter accepted, or nothing to charge


class DamageStatus(str, Enum):
    new = "new"  # found at return, not at pickup, high confidence
    pre_existing = "pre_existing"  # already at pickup: never charged
    needs_confirmation = "needs_confirmation"  # low confidence: never charged until staff confirms
    confirmed = "confirmed"  # staff confirmed it is new
    rejected = "rejected"  # staff rejected it: never charged


class ClaimDamage(BaseModel):
    damage: Damage
    status: DamageStatus
    photo_status: PhotoStatus = PhotoStatus.verified  # tampered -> excluded from charging
    decision: DecideResponse | None = None  # only for chargeable damages (new / confirmed, verified photo)


# POST /rentals/{rental_id}/return            (staff)  -> Claim  (runs vision /compare, rental -> returned)
# GET  /rentals/{rental_id}/claim                      -> Claim
# POST /claims/{claim_id}/damages/{damage_id}/review  (staff, ReviewDamageRequest) -> Claim
# POST /claims/{claim_id}/approve             (staff)  -> Claim (awaiting_staff_review -> staff_approved)
# POST /claims/{claim_id}/accept              (renter) -> Claim (staff_approved -> closed)
# POST /claims/{claim_id}/dispute             (renter) -> Claim (staff_approved -> disputed)
class Claim(BaseModel):
    claim_id: str
    rental_id: str
    status: ClaimStatus
    traffic_accident: bool = False  # False -> Najm is skipped
    najm_report_id: str | None = None
    renter_fault_percent: int | None = Field(default=None, ge=0, le=100)  # from Najm
    fault: Fault = Fault.unknown  # 0% -> other_party, 100% -> renter, anything else -> unknown (staff review)
    taqdeer_amount_sar: float | None = None  # paid by the other party's insurer when the renter is 0% at fault
    damages: list[ClaimDamage]
    renter_total_min_sar: float = 0
    renter_total_max_sar: float = 0
    approved_by: str | None = None


class ReviewDamageRequest(BaseModel):
    confirmed: bool  # True -> confirmed, False -> rejected


# ---------- Ask AJEER ----------

# POST /chat
# Before booking: company_id only -> answers from the company policy.
# During a rental: company_id + rental_id -> answers from the rental's contract and policy.
# A scratch photo (photo_url) gets a preliminary range and the cited clause. It never opens a claim.
class ChatRequest(BaseModel):
    company_id: str
    rental_id: str | None = None
    message: str
    photo_url: str | None = None  # PhotoRecord.url of a photo uploaded with stage="incident"


class ChatResponse(BaseModel):
    answer: str
    clauses: list[Clause]
    tools_used: list[str]
    is_estimate: bool = True
    needs_staff: bool = False
