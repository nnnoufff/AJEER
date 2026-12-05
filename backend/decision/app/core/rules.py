"""Liability rules engine — Member 3. Deterministic: no LLM decides who pays.

AJEER never estimates a repair cost. The office enters it (repair_cost_sar) from its workshop invoice;
the rules decide who pays and cap the renter's share by the contract.
Rules, in order (confirm each against real policies before implementing):
  R1  damage not new (is_new=False)                    -> office, not charged
  R2  normal wear                                      -> office, not charged
  R3  contract breach / exclusion (unlisted driver...) -> renter pays the full repair cost
  R4  comprehensive                                    -> renter pays min(repair cost, deductible), insurer the rest
  R5  third party only                                 -> renter pays the full repair cost
No repair cost yet -> renter_cap_sar is set (deductible, or None = full cost) and renter_amount_sar stays None.
Every response cites the clause it used.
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
