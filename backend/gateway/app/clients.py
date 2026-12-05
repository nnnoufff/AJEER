"""HTTP clients for the other AJEER services. This file IS the integration point.
External systems (Najm, Taqdeer, Tajeer) are in app/integrations/, not here.

Each function calls one endpoint and returns the contract model.
Until a service is ready, run it with MOCK=true and these calls get its fixtures.
"""

from ajeer_contracts.decision import (
    DecideRequest,
    DecideResponse,
    EstimateRequest,
    EstimateResponse,
    FeeRequest,
    FeeResponse,
)
from ajeer_contracts.common import View
from ajeer_contracts.policy import PolicyTerms, SearchRequest, SearchResponse
from ajeer_contracts.vision import CompareRequest, CompareResponse, InspectResponse


# Vision (Member 1)
def vision_inspect(rental_id: str, view: View, image_bytes: bytes) -> InspectResponse:
    """POST {VISION_URL}/inspect"""
    raise NotImplementedError


def vision_compare(req: CompareRequest) -> CompareResponse:
    """POST {VISION_URL}/compare"""
    raise NotImplementedError


# Policy (Member 2)
# The policy is per company. The policy service still names the key `office_id`:
# pass company_id as that value until Member 2 renames it.
def policy_terms(company_id: str) -> PolicyTerms:
    """GET {POLICY_URL}/terms/{company_id}"""
    raise NotImplementedError


def policy_search(req: SearchRequest) -> SearchResponse:  # req.office_id = company_id
    """POST {POLICY_URL}/search"""
    raise NotImplementedError


# Decision (Member 3)
def decision_decide(req: DecideRequest) -> DecideResponse:
    """POST {DECISION_URL}/decide"""
    raise NotImplementedError


def decision_estimate(req: EstimateRequest) -> EstimateResponse:
    """POST {DECISION_URL}/estimate"""
    raise NotImplementedError


def decision_fees(req: FeeRequest) -> FeeResponse:
    """POST {DECISION_URL}/fees"""
    raise NotImplementedError
