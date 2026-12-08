"""Every fixture must match its contract. CI runs this on every PR."""

import pytest

from ajeer_contracts import decision, gateway, policy, vision
from ajeer_contracts.mock import load_fixture

CASES = [
    ("vision/inspect.json", vision.InspectResponse),
    ("vision/compare.json", vision.CompareResponse),
    ("policy/terms/CO-01.json", policy.PolicyTerms),
    ("policy/terms/CO-02.json", policy.PolicyTerms),
    ("policy/terms/CO-03.json", policy.PolicyTerms),
    ("policy/upload.json", policy.UploadPolicyResponse),
    ("policy/search.json", policy.SearchResponse),
    ("decision/decide.json", decision.DecideResponse),
    ("decision/fees.json", decision.FeeResponse),
    ("decision/search.json", decision.CarSearchResponse),
    ("gateway/login.json", gateway.LoginResponse),
    ("gateway/login_office.json", gateway.LoginResponse),
    ("gateway/companies.json", gateway.CompaniesResponse),
    ("gateway/cars.json", gateway.CarsResponse),
    ("gateway/rental.json", gateway.Rental),
    ("gateway/rentals.json", gateway.RentalsResponse),
    ("gateway/dashboard.json", gateway.OfficeDashboard),
    ("gateway/payment.json", gateway.Payment),
    ("gateway/photo.json", gateway.PhotoRecord),
    ("gateway/return_report.json", gateway.ReturnReport),
    ("gateway/reputation.json", gateway.RenterReputation),
    ("gateway/deposit.json", gateway.DepositSuggestion),
    ("gateway/maintenance.json", gateway.MaintenanceResponse),
    ("gateway/chat.json", gateway.ChatResponse),
    ("gateway/chat_search.json", gateway.ChatResponse),
]


@pytest.mark.parametrize("name,model", CASES)
def test_fixture_matches_contract(name, model):
    model.model_validate(load_fixture(name))


def test_every_office_has_terms():
    for company in load_fixture("gateway/companies.json")["companies"]:
        assert load_fixture(f"policy/terms/{company['company_id']}.json")["company_id"] == company["company_id"]


def test_return_report_total_adds_up():
    r = gateway.ReturnReport.model_validate(load_fixture("gateway/return_report.json"))
    charged = sum(d.decision.renter_amount_sar or 0 for d in r.damages if d.decision)
    assert r.renter_total_sar == charged + sum(f.amount_sar for f in r.fees)


def test_offers_cheapest_first():
    prices = [o.car.daily_rate_sar for o in decision.CarSearchResponse.model_validate(load_fixture("decision/search.json")).offers]
    assert prices == sorted(prices)
