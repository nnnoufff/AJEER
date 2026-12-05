"""Claims — Member 4. Built by the gateway after the return inspection.

Flow: return photos -> vision /compare -> one ClaimDamage per damage (lifecycle.damage_status)
-> Najm adapter if traffic accident -> Taqdeer adapter -> decision /decide for chargeable damages
-> awaiting_staff_review -> staff approves -> renter accepts (closed) or disputes.
"""

from ajeer_contracts.gateway import Claim, Rental


def create_from_return(rental: Rental, traffic_accident: bool = False) -> Claim:
    """Run /compare on the stored pickup/return photos, verify every photo hash,
    build the claim and set the rental to returned."""
    raise NotImplementedError


def get_for_rental(rental_id: str) -> Claim:
    raise NotImplementedError


def review_damage(claim_id: str, damage_id: str, confirmed: bool, staff_id: str) -> Claim:
    """Staff confirms or rejects a needs_confirmation damage (lifecycle.review_damage), then recompute totals."""
    raise NotImplementedError


def approve(claim_id: str, staff_id: str) -> Claim:
    """awaiting_staff_review -> staff_approved. Blocked while any damage is needs_confirmation."""
    raise NotImplementedError


def accept(claim_id: str, renter_id: str) -> Claim:
    """staff_approved -> closed."""
    raise NotImplementedError


def dispute(claim_id: str, renter_id: str) -> Claim:
    """staff_approved -> disputed."""
    raise NotImplementedError
