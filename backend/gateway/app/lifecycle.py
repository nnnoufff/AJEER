"""Status rules for rentals, claims and damages — Member 4.

Pure functions (no database) so they are easy to test. db.py stores the results.
"""

from ajeer_contracts.decision import Fault
from ajeer_contracts.gateway import (
    ClaimDamage,
    ClaimStatus,
    DamageStatus,
    PhotoStatus,
    RentalStatus,
)
from ajeer_contracts.vision import Damage

# Below this confidence a new damage is needs_confirmation (agree the value with Member 1).
CONFIDENCE_THRESHOLD = 0.75

RENTAL_NEXT = {
    RentalStatus.contracted: RentalStatus.active,  # renter acknowledged the pickup report
    RentalStatus.active: RentalStatus.returned,  # return inspection done
    RentalStatus.returned: RentalStatus.closed,  # contract closed in Tajeer
}

CLAIM_MOVES = {
    ClaimStatus.awaiting_najm: {ClaimStatus.awaiting_taqdeer, ClaimStatus.awaiting_staff_review},
    ClaimStatus.awaiting_taqdeer: {ClaimStatus.awaiting_staff_review},
    ClaimStatus.awaiting_staff_review: {ClaimStatus.staff_approved},
    ClaimStatus.staff_approved: {ClaimStatus.closed, ClaimStatus.disputed},
    ClaimStatus.disputed: {ClaimStatus.closed},
    ClaimStatus.closed: set(),
}


class InvalidTransition(ValueError):
    pass


def next_rental_status(current: RentalStatus, target: RentalStatus) -> RentalStatus:
    if RENTAL_NEXT.get(current) != target:
        raise InvalidTransition(f"rental cannot go from {current.value} to {target.value}")
    return target


def move_claim(current: ClaimStatus, target: ClaimStatus) -> ClaimStatus:
    if target not in CLAIM_MOVES[current]:
        raise InvalidTransition(f"claim cannot go from {current.value} to {target.value}")
    return target


def first_claim_status(traffic_accident: bool) -> ClaimStatus:
    """With a traffic accident wait for Najm first; otherwise Najm is skipped."""
    return ClaimStatus.awaiting_najm if traffic_accident else ClaimStatus.awaiting_taqdeer


def fault_from_najm(renter_fault_percent: int | None) -> Fault:
    """0% -> other party, 100% -> renter, anything else (or no report) -> unknown = staff review.
    Partial fault (25/50/75%) is an open question for Member 3."""
    if renter_fault_percent == 0:
        return Fault.other_party
    if renter_fault_percent == 100:
        return Fault.renter
    return Fault.unknown


def damage_status(damage: Damage) -> DamageStatus:
    """Initial status from vision /compare."""
    if damage.is_new is False:
        return DamageStatus.pre_existing
    if damage.is_new is None or damage.confidence < CONFIDENCE_THRESHOLD:
        return DamageStatus.needs_confirmation
    return DamageStatus.new


def review_damage(status: DamageStatus, confirmed: bool) -> DamageStatus:
    """Staff decision. Only needs_confirmation damages are reviewed."""
    if status is not DamageStatus.needs_confirmation:
        raise InvalidTransition(f"damage in status {status.value} is not waiting for review")
    return DamageStatus.confirmed if confirmed else DamageStatus.rejected


def is_chargeable(item: ClaimDamage) -> bool:
    """Only new/confirmed damages on a verified photo can be charged.
    needs_confirmation, pre_existing, rejected and tampered photos are never charged."""
    return item.status in (DamageStatus.new, DamageStatus.confirmed) and item.photo_status is PhotoStatus.verified


def renter_totals(items: list[ClaimDamage], fault: Fault) -> tuple[float, float]:
    """Renter's min/max total. Renter 0% at fault (other_party) pays nothing:
    the Taqdeer amount goes to the other party's insurer."""
    if fault is Fault.other_party:
        return 0.0, 0.0
    lo = hi = 0.0
    for item in items:
        if is_chargeable(item) and item.decision:
            lo += item.decision.renter_share_min_sar
            hi += item.decision.renter_share_max_sar
    return lo, hi
