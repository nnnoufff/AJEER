"""Unit tests for the gateway's own logic (no database, no network)."""

import pytest

from ajeer_contracts.decision import Fault
from ajeer_contracts.gateway import Claim, ClaimStatus, DamageStatus, PhotoStatus, RentalStatus
from ajeer_contracts.mock import load_fixture
from app import lifecycle as lc
from app.integrations import najm, tajeer, taqdeer


def claim() -> Claim:
    return Claim.model_validate(load_fixture("gateway/claim.json"))


def test_rental_moves_in_order():
    assert lc.next_rental_status(RentalStatus.contracted, RentalStatus.active) is RentalStatus.active
    with pytest.raises(lc.InvalidTransition):
        lc.next_rental_status(RentalStatus.contracted, RentalStatus.closed)


def test_claim_moves():
    assert lc.first_claim_status(False) is ClaimStatus.awaiting_taqdeer
    assert lc.first_claim_status(True) is ClaimStatus.awaiting_najm
    with pytest.raises(lc.InvalidTransition):
        lc.move_claim(ClaimStatus.awaiting_taqdeer, ClaimStatus.closed)


def test_fault_from_najm():
    assert lc.fault_from_najm(0) is Fault.other_party
    assert lc.fault_from_najm(100) is Fault.renter
    assert lc.fault_from_najm(50) is Fault.unknown
    assert lc.fault_from_najm(None) is Fault.unknown


def test_damage_status_from_compare():
    statuses = {d.damage.damage_id: lc.damage_status(d.damage) for d in claim().damages}
    assert statuses == {"d-001": DamageStatus.new, "d-002": DamageStatus.pre_existing, "d-003": DamageStatus.needs_confirmation}


def test_review_only_needs_confirmation():
    assert lc.review_damage(DamageStatus.needs_confirmation, True) is DamageStatus.confirmed
    assert lc.review_damage(DamageStatus.needs_confirmation, False) is DamageStatus.rejected
    with pytest.raises(lc.InvalidTransition):
        lc.review_damage(DamageStatus.new, True)


def test_needs_confirmation_and_tampered_never_charged():
    items = claim().damages
    assert [lc.is_chargeable(d) for d in items] == [True, False, False]
    tampered = items[0].model_copy(update={"photo_status": PhotoStatus.tampered})
    assert not lc.is_chargeable(tampered)


def test_renter_totals():
    items = claim().damages
    assert lc.renter_totals(items, Fault.renter) == (1800, 2000)
    assert lc.renter_totals(items, Fault.other_party) == (0, 0)  # 0% at fault pays nothing


def test_fixture_totals_match_rules():
    c = claim()
    assert (c.renter_total_min_sar, c.renter_total_max_sar) == lc.renter_totals(c.damages, c.fault)


def test_mocked_integrations():
    assert najm.get_report("R-2026-0412", "ACC-1").renter_fault_percent == 0
    assert taqdeer.get_assessment("C-1", ["d-001"]).amount_sar > 0
    c = tajeer.create_contract("R-2026-0412")
    assert c.contract_no.startswith("TJ-MOCK-") and not c.closed
    assert tajeer.close_contract(c.contract_no).closed
