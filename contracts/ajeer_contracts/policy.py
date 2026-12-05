"""Contracts for backend/policy (Member 2)."""

from pydantic import BaseModel, Field

from .common import Clause, InsuranceType


class PolicyTerms(BaseModel):
    """Fixed extraction schema. Every company policy is mapped to this shape."""

    company_id: str
    insurance_type: InsuranceType
    deductible_sar: float | None = None  # comprehensive only
    daily_rate_sar: float | None = None
    min_driver_age: int | None = None
    additional_drivers_allowed: bool | None = None
    extension_notice_hours: int | None = None
    late_fee_per_hour_sar: float | None = None
    early_return_refund: bool | None = None
    fuel_fee_per_eighth_sar: float | None = None  # missing fuel at return, per 1/8 tank
    km_limit_per_day: int | None = None
    extra_km_fee_sar: float | None = None  # per km over the limit
    exclusions: list[str] = []
    clauses: list[Clause] = []


# POST /policies  (multipart: company_id, file)
class UploadPolicyResponse(BaseModel):
    policy_id: str
    company_id: str
    terms: PolicyTerms


# GET /terms/{company_id} -> PolicyTerms


# POST /search
class SearchRequest(BaseModel):
    company_id: str
    question: str
    top_k: int = 3


class SearchResponse(BaseModel):
    answer: str
    clauses: list[Clause]  # must not be empty unless confidence is low
    confidence: float = Field(ge=0, le=1)
