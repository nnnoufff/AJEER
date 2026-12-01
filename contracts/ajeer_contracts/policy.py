"""Contracts for services/policy (Member 2)."""

from pydantic import BaseModel, Field

from .common import Clause, InsuranceType


class PolicyTerms(BaseModel):
    """Fixed extraction schema. Every office policy is mapped to this shape."""

    office_id: str
    insurance_type: InsuranceType
    deductible_sar: float | None = None  # comprehensive only
    daily_rate_sar: float | None = None
    min_driver_age: int | None = None
    additional_drivers_allowed: bool | None = None
    extension_notice_hours: int | None = None
    late_fee_per_hour_sar: float | None = None
    early_return_refund: bool | None = None
    exclusions: list[str] = []
    clauses: list[Clause] = []


# POST /policies  (multipart: office_id, file)
class UploadPolicyResponse(BaseModel):
    policy_id: str
    office_id: str
    terms: PolicyTerms


# GET /terms/{office_id} -> PolicyTerms


# POST /search
class SearchRequest(BaseModel):
    office_id: str
    question: str
    top_k: int = 3


class SearchResponse(BaseModel):
    answer: str
    clauses: list[Clause]  # must not be empty unless confidence is low
    confidence: float = Field(ge=0, le=1)
