"""Status rules for rentals, return reports and damages — Member 4.

Pure functions (no database) so they are easy to test. db.py and reports.py store the results.
"""

from ajeer_contracts.decision import FeeResponse
from ajeer_contracts.gateway import (
    DamageStatus,
    PhotoStatus,
    RentalStatus,
    ReportDamage,
    ReportStatus,
)
from ajeer_contracts.vision import Damage

# Below this confidence a new damage is needs_confirmation (agree the value with Member 1).
CONFIDENCE_THRESHOLD = 0.75

RENTAL_MOVES = {
    RentalStatus.requested: {RentalStatus.contracted, RentalStatus.rejected, RentalStatus.cancelled},  # office accepts or rejects; renter cancels
    RentalStatus.rejected: set(),
    RentalStatus.cancelled: set(),
    RentalStatus.contracted: {RentalStatus.active, RentalStatus.cancelled},  # renter acknowledged pickup; office cancels (refund)
    RentalStatus.active: {RentalStatus.returned},  # office received the car
    RentalStatus.returned: {RentalStatus.closed},  # report closed, Tajeer contract closed
    RentalStatus.closed: set(),
}

REPORT_MOVES = {
    ReportStatus.awaiting_office_review: {ReportStatus.awaiting_renter, ReportStatus.closed},  # closed when total is 0
    ReportStatus.awaiting_renter: {ReportStatus.closed, ReportStatus.disputed},  # renter pays or disputes
    # The office answers a dispute (reports.resolve_dispute): an agreed lower amount goes back to the renter to pay,
    # or the claim is dropped (closed). If they still disagree: TGA 4801 Art. 56, an accredited assessor.
    ReportStatus.disputed: {ReportStatus.awaiting_renter, ReportStatus.closed},
    ReportStatus.closed: set(),
}

REVIEWABLE = (DamageStatus.new, DamageStatus.needs_confirmation)


class InvalidTransition(ValueError):
    pass


def move_rental(current: RentalStatus, target: RentalStatus) -> RentalStatus:
    if target not in RENTAL_MOVES[current]:
        raise InvalidTransition(f"rental cannot go from {current.value} to {target.value}")
    return target


def move_report(current: ReportStatus, target: ReportStatus) -> ReportStatus:
    if target not in REPORT_MOVES[current]:
        raise InvalidTransition(f"report cannot go from {current.value} to {target.value}")
    return target


def damage_status(damage: Damage) -> DamageStatus:
    """Initial status from vision /compare."""
    if damage.is_new is False:
        return DamageStatus.pre_existing
    if damage.is_new is None or damage.confidence < CONFIDENCE_THRESHOLD:
        return DamageStatus.needs_confirmation
    return DamageStatus.new


def review_damage(status: DamageStatus, confirmed: bool, repair_cost_sar: float | None) -> DamageStatus:
    """Office decision on a new or needs_confirmation damage. A confirmed damage needs a repair cost."""
    if status not in REVIEWABLE:
        raise InvalidTransition(f"damage in status {status.value} cannot be reviewed")
    if confirmed and repair_cost_sar is None:
        raise ValueError("a confirmed damage needs repair_cost_sar (from the workshop invoice or quote)")
    return DamageStatus.confirmed if confirmed else DamageStatus.rejected


def is_chargeable(item: ReportDamage) -> bool:
    """Only new/confirmed damages on a verified photo can be charged.
    needs_confirmation, pre_existing, rejected and tampered photos are never charged."""
    return item.status in (DamageStatus.new, DamageStatus.confirmed) and item.photo_status is PhotoStatus.verified


def can_approve(items: list[ReportDamage]) -> bool:
    """The office can approve only when no damage is waiting for confirmation
    and every chargeable damage has a decision with an amount."""
    for item in items:
        if item.status is DamageStatus.needs_confirmation:
            return False
        if is_chargeable(item) and (item.decision is None or item.decision.renter_amount_sar is None):
            return False
    return True


def renter_total(items: list[ReportDamage], fees: list[FeeResponse]) -> float:
    """Chargeable damages (amount from decision) + fees from the policy."""
    damages = sum(i.decision.renter_amount_sar or 0 for i in items if is_chargeable(i) and i.decision)
    return damages + sum(f.amount_sar for f in fees)


def after_office_approval(total_sar: float) -> ReportStatus:
    """Nothing to charge (0, or a refund below 0) -> closed straight away; otherwise the renter accepts (pays) or disputes."""
    return ReportStatus.closed if total_sar <= 0 else ReportStatus.awaiting_renter
