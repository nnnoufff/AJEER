"""Liability rules engine — Member 3. Deterministic: no LLM decides who pays.

Rules (confirm each against real policies before implementing):
  R1  damage not new (is_new=False)            -> office, not charged
  R2  comprehensive + renter at fault          -> renter pays deductible (capped at repair cost)
  R3  third_party only + renter at fault       -> renter pays per office policy
  R4  other party at fault (Najm report)       -> other_party_insurer
  R5  normal wear                              -> office, not charged
  R6  exclusion (unlisted driver, breach, ...) -> renter pays full cost
  R7  fault unknown / low confidence           -> needs_staff_review=True
"""

from ajeer_contracts.decision import DecideRequest, DecideResponse


def decide(req: DecideRequest) -> DecideResponse:
    """Apply the rules above in order and return the first match."""
    raise NotImplementedError


def is_normal_wear(req: DecideRequest) -> bool:
    raise NotImplementedError


def hits_exclusion(req: DecideRequest) -> bool:
    raise NotImplementedError


def split_comprehensive(req: DecideRequest) -> DecideResponse:
    raise NotImplementedError


def split_third_party(req: DecideRequest) -> DecideResponse:
    raise NotImplementedError
