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
    ("gateway/extension.json", gateway.Extension),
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


def test_chat_search_carries_the_filters():
    """The chat's "see all results" link opens the same search: dates and the renter's budget."""
    r = gateway.ChatResponse.model_validate(load_fixture("gateway/chat_search.json"))
    assert r.search is not None and r.search.max_daily_rate_sar == 200
    assert all(o.within_budget == (o.car.daily_rate_sar <= 200) for o in r.offers)


def test_pickup_readings_and_cancel():
    """Pickup odometer and fuel are kept on the rental (extra km and missing fuel are measured from them);
    a renter may cancel before the office accepts."""
    r = gateway.Rental.model_validate({**load_fixture("gateway/rental.json"), "pickup_odometer_km": 41200, "pickup_fuel_eighths": 8})
    assert r.pickup_odometer_km == 41200
    assert gateway.RentalStatus("cancelled") is gateway.RentalStatus.cancelled
    gateway.PickupRequest(odometer_km=41200, fuel_eighths=6)
    with pytest.raises(ValueError):
        gateway.PickupRequest(odometer_km=41200, fuel_eighths=9)


def test_extension_licence_tank_and_car_photos():
    from datetime import date

    from ajeer_contracts.common import Car

    assert gateway.PaymentPurpose("extension") and gateway.ExtensionStatus("pending")
    with pytest.raises(ValueError):
        gateway.ExtensionRequest(days=0)
    req = gateway.BookingRequest(car_id="CAR-0011", start_at="2026-11-17T10:00:00+03:00",
                                 end_at="2026-11-18T10:00:00+03:00", licence_expiry="2027-01-31")
    assert req.licence_expiry == date(2027, 1, 31)
    car = Car.model_validate({**load_fixture("gateway/cars.json")["cars"][0], "tank_liters": 60})
    assert car.tank_liters == 60 and car.photo_urls == []
    assert gateway.OfficeDashboard.model_validate(load_fixture("gateway/dashboard.json")).extensions == []
    with pytest.raises(ValueError):
        gateway.OfficeCancelRequest(reason="")
