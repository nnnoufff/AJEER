"""Contracts for backend/decision (Member 3).

Decision is plain code: it never guesses money. Every amount comes from the office's policy
(deductible, daily rate, fees) or from a repair cost the office entered from its workshop invoice.
"""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field

from .common import Car, CarCategory, Clause, InsuranceType
from .policy import PolicyTerms
from .vision import Damage


class Payer(str, Enum):
    renter = "renter"
    insurer = "insurer"
    office = "office"  # pre-existing / normal wear: not charged
    none = "none"


# POST /decide
# One damage. repair_cost_sar is entered by the office at review (workshop invoice or quote); AJEER never estimates it.
class DecideRequest(BaseModel):
    rental_id: str
    damage: Damage
    terms: PolicyTerms
    driver_listed: bool = True  # False -> contract breach (exclusion)
    repair_cost_sar: float | None = Field(default=None, ge=0)


class DecideResponse(BaseModel):
    damage_id: str
    payer: Payer
    rule_id: str  # e.g. "R4_comprehensive_deductible"
    renter_cap_sar: float | None = None  # most the renter can pay under the contract (None = full repair cost)
    renter_amount_sar: float | None = None  # min(repair cost, cap); None until the office enters the repair cost
    insurer_amount_sar: float | None = None
    clause: Clause | None = None
    needs_staff_review: bool = False


class FeeKind(str, Enum):
    extend = "extend"
    early_return = "early_return"
    late_return = "late_return"
    fuel = "fuel"
    extra_km = "extra_km"


# POST /fees
class FeeRequest(BaseModel):
    rental_id: str
    terms: PolicyTerms
    kind: FeeKind
    days: int = 0
    hours: int = 0
    fuel_eighths_missing: int = Field(default=0, ge=0, le=8)  # fuel: tank measured in eighths
    extra_km: int = Field(default=0, ge=0)


class FeeResponse(BaseModel):
    kind: FeeKind
    amount_sar: float
    breakdown: list[str]  # human-readable steps, e.g. "2 days x 180 SAR"
    clause: Clause | None = None


# ---------- Car search (marketplace) ----------

class Booking(BaseModel):
    """An existing booking of a car, used to compute availability."""

    car_id: str
    start_at: datetime
    end_at: datetime


class SearchFilters(BaseModel):
    start_at: datetime
    end_at: datetime
    city: str | None = None
    category: CarCategory | None = None
    max_daily_rate_sar: float | None = Field(default=None, ge=0)  # the renter's budget per day


# POST /search
# The gateway sends the cars, their bookings and each office's terms; decision filters and ranks them.
class CarSearchRequest(BaseModel):
    filters: SearchFilters
    cars: list[Car]
    bookings: list[Booking]
    terms: dict[str, PolicyTerms]  # company_id -> that office's terms


class CarOffer(BaseModel):
    car: Car
    company_name: str
    days: int
    total_sar: float  # days x daily rate (from the car)
    insurance_type: InsuranceType
    deductible_sar: float | None = None
    within_budget: bool = True


class CarSearchResponse(BaseModel):
    offers: list[CarOffer]  # available cars, cheapest first
    alternatives: bool = False  # True when nothing matched the category/budget and these are the closest options
