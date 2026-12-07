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

needs_staff_review is set when a charge has no clause to cite, or when a comprehensive policy has no deductible.
"""

from ajeer_contracts.common import DamageType, InsuranceType, Severity
from ajeer_contracts.decision import DecideRequest, DecideResponse, Payer

from app.core.clauses import find_clause

R1 = "R1_pre_existing"
R2 = "R2_normal_wear"
R3 = "R3_contract_breach"
R4 = "R4_comprehensive_deductible"
R5 = "R5_third_party_full"

# Normal wear: never charged. Empty on purpose: the TGA car rental regulation and the unified contract have
# no wear exemption (the renter returns the car "in the same condition"). Wear is decided by the office at
# review (it rejects the damage). Add (type, severity) pairs here only if an office's policy defines wear.
# See docs/team/DECISION_RESEARCH.md.
NORMAL_WEAR: set[tuple[DamageType, Severity]] = set()


def _money(x: float) -> float:
    return round(float(x), 2)


def decide(req: DecideRequest) -> DecideResponse:
    """Apply the rules above in order and return the first match."""
    d = req.damage
    if d.is_new is False:
        return DecideResponse(damage_id=d.damage_id, payer=Payer.office, rule_id=R1, renter_cap_sar=0, renter_amount_sar=0)
    if is_normal_wear(req):
        return DecideResponse(damage_id=d.damage_id, payer=Payer.office, rule_id=R2, renter_cap_sar=0, renter_amount_sar=0)
    if hits_exclusion(req):
        return _full_cost(req, R3, find_clause(req.terms, "breach"))
    if req.terms.insurance_type == InsuranceType.comprehensive:
        return split_comprehensive(req)
    return split_third_party(req)


def is_normal_wear(req: DecideRequest) -> bool:
    return (req.damage.type, req.damage.severity) in NORMAL_WEAR


def hits_exclusion(req: DecideRequest) -> bool:
    """A contract breach the gateway can tell us about. Today that is an unlisted driver only;
    off-road use and driving outside KSA are in the exclusions but nothing in DecideRequest reports them."""
    return not req.driver_listed


def split_comprehensive(req: DecideRequest) -> DecideResponse:
    """Renter pays min(repair cost, deductible); the insurer pays the rest."""
    cap = req.terms.deductible_sar
    clause = find_clause(req.terms, "deductible")
    if cap is None:
        # Comprehensive without a deductible in the extracted terms: we cannot cap, so staff must check the policy.
        resp = _full_cost(req, R4, clause)
        resp.needs_staff_review = True
        return resp
    cost = req.repair_cost_sar
    renter = None if cost is None else _money(min(cost, cap))
    insurer = None if cost is None else _money(max(0.0, cost - cap))
    return DecideResponse(
        damage_id=req.damage.damage_id,
        payer=Payer.renter,
        rule_id=R4,
        renter_cap_sar=_money(cap),
        renter_amount_sar=renter,
        insurer_amount_sar=insurer,
        clause=clause,
        needs_staff_review=clause is None,
    )


def split_third_party(req: DecideRequest) -> DecideResponse:
    """Third-party cover does not pay for the rented car: the renter pays the full repair cost."""
    return _full_cost(req, R5, find_clause(req.terms, "third_party"))


def _full_cost(req: DecideRequest, rule_id: str, clause) -> DecideResponse:
    cost = req.repair_cost_sar
    return DecideResponse(
        damage_id=req.damage.damage_id,
        payer=Payer.renter,
        rule_id=rule_id,
        renter_cap_sar=None,  # no cap: the full repair cost
        renter_amount_sar=None if cost is None else _money(cost),
        insurer_amount_sar=None if cost is None else 0,
        clause=clause,
        needs_staff_review=clause is None,
    )
