"""Every fixture must match its contract. CI runs this on every PR."""

import pytest

from ajeer_contracts import decision, gateway, policy, vision
from ajeer_contracts.mock import load_fixture

CASES = [
    ("vision/inspect.json", vision.InspectResponse),
    ("vision/compare.json", vision.CompareResponse),
    ("policy/terms.json", policy.PolicyTerms),
    ("policy/upload.json", policy.UploadPolicyResponse),
    ("policy/search.json", policy.SearchResponse),
    ("decision/decide.json", decision.DecideResponse),
    ("decision/estimate.json", decision.EstimateResponse),
    ("decision/fees.json", decision.FeeResponse),
    ("gateway/login.json", gateway.LoginResponse),
    ("gateway/rental.json", gateway.Rental),
    ("gateway/photo.json", gateway.PhotoRecord),
    ("gateway/chat.json", gateway.ChatResponse),
    ("gateway/cars.json", gateway.CarsResponse),
    ("gateway/claim.json", gateway.Claim),
]


@pytest.mark.parametrize("name,model", CASES)
def test_fixture_matches_contract(name, model):
    model.model_validate(load_fixture(name))
