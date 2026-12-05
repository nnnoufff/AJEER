"""Return reports — Member 4. Built when the office receives the car.

Flow: office presses "received" -> rental returned, car awaiting_review
-> vision /compare on the 8 pickup and 8 return photos -> one ReportDamage per damage (lifecycle.damage_status)
-> photo hashes verified (tampered -> excluded) -> fees from decision /fees (late return, fuel, extra km)
-> office reviews each new / needs_confirmation damage and enters the repair cost -> decision /decide
-> office approves -> renter pays (closed) or disputes.
AJEER never estimates a repair cost: the office enters it, and decision caps the renter's share by the contract.
"""

from ajeer_contracts.gateway import ReturnReport


def create_on_receive(rental_id: str, office_user_id: str) -> ReturnReport:
    """Set received_at, rental -> returned, car -> awaiting_review, run /compare, verify hashes, add fees."""
    raise NotImplementedError


def get_for_rental(rental_id: str) -> ReturnReport:
    raise NotImplementedError


def review_damage(report_id: str, damage_id: str, confirmed: bool, repair_cost_sar: float | None, office_user_id: str) -> ReturnReport:
    """lifecycle.review_damage, then decision /decide for a confirmed damage, then recompute the total."""
    raise NotImplementedError


def approve(report_id: str, office_user_id: str) -> ReturnReport:
    """Blocked until lifecycle.can_approve. Then lifecycle.after_office_approval(total).
    If closed straight away: close the rental (Tajeer) and set the car available."""
    raise NotImplementedError


def dispute(report_id: str, renter_id: str, reason: str) -> ReturnReport:
    """awaiting_renter -> disputed."""
    raise NotImplementedError


def close_after_payment(report_id: str) -> ReturnReport:
    """Called by payments when the renter paid: report -> closed, Tajeer contract closed, rental -> closed,
    car -> available (or maintenance if the office chose it)."""
    raise NotImplementedError
