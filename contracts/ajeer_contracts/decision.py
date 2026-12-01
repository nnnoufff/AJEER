"""Contracts for services/decision (Member 3)."""

from enum import Enum

from pydantic import BaseModel, Field

from .common import Clause
from .policy import PolicyTerms
from .vision import Damage


class Fault(str, Enum):
    renter = "renter"
    other_party = "other_party"  # per Najm report
    unknown = "unknown"


class Payer(str, Enum):
    renter = "renter"
    insurer = "insurer"
    other_party_insurer = "other_party_insurer"
    office = "office"  # normal wear / pre-existing
    none = "none"


# POST /decide
class DecideRequest(BaseModel):
    rental_id: str
    damage: Damage
    terms: PolicyTerms
    fault: Fault = Fault.unknown
    najm_report_id: str | None = None
    driver_listed: bool = True
    repair_cost_min_sar: float | None = None
    repair_cost_max_sar: float | None = None


class DecideResponse(BaseModel):
    damage_id: str
    payer: Payer
    rule_id: str  # e.g. "R2_comprehensive_renter_fault"
    renter_share_min_sar: float
    renter_share_max_sar: float
    insurer_share_min_sar: float
    insurer_share_max_sar: float
    clause: Clause | None = None
    needs_staff_review: bool = False


# POST /estimate
class EstimateRequest(BaseModel):
    damage: Damage
    car_make: str | None = None
    car_model: str | None = None
    car_year: int | None = None


class EstimateResponse(BaseModel):
    damage_id: str
    cost_min_sar: float = Field(ge=0)
    cost_max_sar: float = Field(ge=0)
    model_version: str


class FeeKind(str, Enum):
    extend = "extend"
    early_return = "early_return"
    late_return = "late_return"


# POST /fees
class FeeRequest(BaseModel):
    rental_id: str
    terms: PolicyTerms
    kind: FeeKind
    days: int = 0
    hours: int = 0


class FeeResponse(BaseModel):
    kind: FeeKind
    amount_sar: float
    breakdown: list[str]  # human-readable steps, e.g. "2 days x 180 SAR"
    clause: Clause | None = None
