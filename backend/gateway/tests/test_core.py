"""Unit tests for the gateway's own logic (no database, no network)."""

import pytest

from ajeer_contracts.decision import FeeResponse
from ajeer_contracts.gateway import DamageStatus, PhotoStatus, RentalStatus, ReportStatus, ReturnReport
from ajeer_contracts.mock import load_fixture
from app import lifecycle as lc
from app.integrations import payment, tajeer


def report() -> ReturnReport:
    return ReturnReport.model_validate(load_fixture("gateway/return_report.json"))


def test_rental_moves():
    assert lc.move_rental(RentalStatus.requested, RentalStatus.contracted) is RentalStatus.contracted
    assert lc.move_rental(RentalStatus.requested, RentalStatus.rejected) is RentalStatus.rejected
    with pytest.raises(lc.InvalidTransition):
        lc.move_rental(RentalStatus.requested, RentalStatus.active)  # the office must accept first
    with pytest.raises(lc.InvalidTransition):
        lc.move_rental(RentalStatus.active, RentalStatus.closed)  # the office must receive the car first


def test_report_moves():
    assert lc.move_report(ReportStatus.awaiting_office_review, ReportStatus.awaiting_renter) is ReportStatus.awaiting_renter
    with pytest.raises(lc.InvalidTransition):
        lc.move_report(ReportStatus.awaiting_office_review, ReportStatus.disputed)  # renter disputes only after approval


def test_damage_status_from_compare():
    statuses = {d.damage.damage_id: lc.damage_status(d.damage) for d in report().damages}
    assert statuses == {"d-001": DamageStatus.new, "d-002": DamageStatus.pre_existing, "d-003": DamageStatus.needs_confirmation}


def test_review_needs_repair_cost_when_confirmed():
    assert lc.review_damage(DamageStatus.needs_confirmation, False, None) is DamageStatus.rejected
    assert lc.review_damage(DamageStatus.new, True, 3500) is DamageStatus.confirmed
    with pytest.raises(ValueError):
        lc.review_damage(DamageStatus.new, True, None)
    with pytest.raises(lc.InvalidTransition):
        lc.review_damage(DamageStatus.pre_existing, True, 100)


def test_needs_confirmation_and_tampered_never_charged():
    items = report().damages
    assert [lc.is_chargeable(d) for d in items] == [True, False, False]
    assert not lc.is_chargeable(items[0].model_copy(update={"photo_status": PhotoStatus.tampered}))


def test_approve_blocked_while_needs_confirmation():
    items = report().damages
    assert not lc.can_approve(items)
    reviewed = [items[0], items[1], items[2].model_copy(update={"status": DamageStatus.rejected})]
    assert lc.can_approve(reviewed)


def test_fixture_total_matches_rules():
    r = report()
    assert r.renter_total_sar == lc.renter_total(r.damages, r.fees) == 2190


def test_zero_total_closes_straight_away():
    assert lc.after_office_approval(0) is ReportStatus.closed
    assert lc.after_office_approval(lc.renter_total([], [FeeResponse(kind="fuel", amount_sar=20, breakdown=[])])) is ReportStatus.awaiting_renter


def test_mocked_integrations():
    c = tajeer.create_contract("R-2026-0412")
    assert c.contract_no == "TJ-MOCK-000412" and not c.closed
    assert tajeer.close_contract(c.contract_no).closed
    paid = payment.charge("R-2026-0412", 540)
    assert paid.ok and paid.amount_sar == 540
    assert payment.refund(paid.provider_ref, 540).ok
