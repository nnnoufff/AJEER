"""HTTP clients for the other AJEER services. This file IS the integration point.
External systems (Tajeer, payment provider) are in app/integrations/, not here.

Each function calls one endpoint and returns the contract model.
Until a service is ready, run it with MOCK=true and these calls get its fixtures.
Errors raise ServiceError with the service's stable code (e.g. policy_not_found), or "unreachable".
"""

import httpx

from ajeer_contracts.common import View
from ajeer_contracts.decision import (
    CarSearchRequest,
    CarSearchResponse,
    DecideRequest,
    DecideResponse,
    FeeRequest,
    FeeResponse,
)
from ajeer_contracts.policy import PolicyTerms, SearchRequest, SearchResponse, UploadPolicyResponse
from ajeer_contracts.vision import CompareRequest, CompareResponse, InspectResponse

from app.config import settings

TIMEOUT = httpx.Timeout(30.0, connect=5.0)
# Uploads, OCR and the first embedding call can be slow (see backend/policy/README.md).
SLOW_TIMEOUT = httpx.Timeout(180.0, connect=5.0)


class ServiceError(Exception):
    def __init__(self, service: str, status: int, code: str, message: str = ""):
        super().__init__(f"{service}: {code} ({status}) {message}".strip())
        self.service = service
        self.status = status
        self.code = code
        self.message = message


def _call(service: str, method: str, url: str, timeout: httpx.Timeout = TIMEOUT, **kwargs) -> dict:
    try:
        res = httpx.request(method, url, timeout=timeout, **kwargs)
    except httpx.HTTPError as e:
        raise ServiceError(service, 0, "unreachable", str(e)) from e
    if res.is_error:
        code, message = f"http_{res.status_code}", res.text[:300]
        try:
            detail = res.json().get("detail")
            if isinstance(detail, dict) and detail.get("code"):
                code, message = detail["code"], detail.get("message", "")
        except ValueError:
            pass
        raise ServiceError(service, res.status_code, code, message)
    return res.json()


# Vision (Member 1)
def vision_inspect(rental_id: str, view: View, image_bytes: bytes) -> InspectResponse:
    """POST {VISION_URL}/inspect"""
    data = _call(
        "vision", "POST", f"{settings.vision_url}/inspect", timeout=SLOW_TIMEOUT,
        data={"rental_id": rental_id, "view": View(view).value},
        files={"photo": (f"{View(view).value}.jpg", image_bytes, "image/jpeg")},
    )
    return InspectResponse.model_validate(data)


def vision_compare(req: CompareRequest) -> CompareResponse:
    """POST {VISION_URL}/compare"""
    data = _call("vision", "POST", f"{settings.vision_url}/compare", timeout=SLOW_TIMEOUT, json=req.model_dump(mode="json"))
    return CompareResponse.model_validate(data)


# Policy (Member 2) — one policy per office (company_id); TGA tables use their own scope ids (REG-...)
def policy_terms(company_id: str) -> PolicyTerms:
    """GET {POLICY_URL}/terms/{company_id}"""
    return PolicyTerms.model_validate(_call("policy", "GET", f"{settings.policy_url}/terms/{company_id}"))


def policy_upload(company_id: str, filename: str, data: bytes, content_type: str | None) -> UploadPolicyResponse:
    """POST {POLICY_URL}/policies: read the office's policy document, extract its terms and index its clauses.
    OCR and embeddings can take a while on a scanned PDF."""
    res = _call("policy", "POST", f"{settings.policy_url}/policies", timeout=SLOW_TIMEOUT,
                data={"company_id": company_id},
                files={"file": (filename or "policy", data, content_type or "application/octet-stream")})
    return UploadPolicyResponse.model_validate(res)


def policy_search(req: SearchRequest) -> SearchResponse:
    """POST {POLICY_URL}/search"""
    data = _call("policy", "POST", f"{settings.policy_url}/search", timeout=SLOW_TIMEOUT, json=req.model_dump(mode="json"))
    return SearchResponse.model_validate(data)


# Decision (Member 3)
def decision_decide(req: DecideRequest) -> DecideResponse:
    """POST {DECISION_URL}/decide"""
    return DecideResponse.model_validate(_call("decision", "POST", f"{settings.decision_url}/decide", json=req.model_dump(mode="json")))


def decision_fees(req: FeeRequest) -> FeeResponse:
    """POST {DECISION_URL}/fees"""
    return FeeResponse.model_validate(_call("decision", "POST", f"{settings.decision_url}/fees", json=req.model_dump(mode="json")))


def decision_search(req: CarSearchRequest) -> CarSearchResponse:
    """POST {DECISION_URL}/search"""
    return CarSearchResponse.model_validate(_call("decision", "POST", f"{settings.decision_url}/search", json=req.model_dump(mode="json")))
