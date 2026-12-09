"""Return reports — Member 4. Built when the office receives the car.

Flow: office presses "received" -> rental returned, car awaiting_review
-> vision /compare on the 8 pickup and 8 return photos -> one ReportDamage per damage (lifecycle.damage_status)
-> photo hashes verified (tampered -> excluded) -> fees from decision /fees (late or early return, fuel, extra km)
-> office reviews each new / needs_confirmation damage and enters the repair cost -> decision /decide
-> office approves -> renter pays (closed) or disputes. A total below 0 (early-return refund larger than the charges)
   is refunded to the renter and the report closes.
AJEER never estimates a repair cost: the office enters it, and decision caps the renter's share by the contract.

A value the office's policy does not give is never guessed: the fee line says it is not in the contract
(amount 0, no clause) and the office settles it.
"""

import math
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select

from ajeer_contracts.common import CarStatus, View
from ajeer_contracts.decision import DecideRequest, DecideResponse, FeeKind, FeeRequest, FeeResponse
from ajeer_contracts.gateway import (
    DamageStatus,
    PaymentPurpose,
    PaymentStatus,
    PhotoStage,
    PhotoStatus,
    RentalStatus,
    ReportDamage,
    ReportStatus,
    ReturnReport,
)
from ajeer_contracts.policy import PolicyTerms
from ajeer_contracts.vision import CompareRequest, Damage
from app import db, lifecycle, storage
from app.clients import ServiceError, decision_decide, decision_fees, vision_compare
from app.config import settings
from app.integrations import payment as provider
from app.terms import for_car
from app.terms import office_terms as policy_terms
from app.integrations import tajeer
from app.models import CarRow, PaymentRow, RentalRow, ReportDamageRow, ReturnReportRow

FULL_TANK = 8  # eighths. A rental acknowledged before pickup readings existed is taken as handed over full.
NOT_IN_CONTRACT = "هالمعلومة مو موجودة في عقد المكتب، والمكتب يحددها معك."


# ---------- reading ----------

def _report(s, row: ReturnReportRow) -> ReturnReport:
    items = s.scalars(select(ReportDamageRow).where(ReportDamageRow.report_id == row.report_id)
                      .order_by(ReportDamageRow.damage_id))
    damages = [ReportDamage(damage=d.damage, status=d.status, photo_status=d.photo_status,
                            repair_cost_sar=None if d.repair_cost_sar is None else float(d.repair_cost_sar),
                            decision=d.decision) for d in items]
    return ReturnReport(report_id=row.report_id, rental_id=row.rental_id, status=row.status, damages=damages,
                        fees=row.fees or [], renter_total_sar=float(row.renter_total_sar),
                        approved_by=row.approved_by, dispute_reason=row.dispute_reason)


def get_for_rental(rental_id: str) -> ReturnReport:
    with db.session() as s:
        row = s.scalar(select(ReturnReportRow).where(ReturnReportRow.rental_id == rental_id))
        if row is None:
            db._get(s, RentalRow, rental_id, "rental")  # 404 rental_not_found if the rental does not exist
            raise db.NotFound("report", rental_id)
        return _report(s, row)


def _get_report(s, report_id: str) -> ReturnReportRow:
    return db._get(s, ReturnReportRow, report_id, "report")


# ---------- helpers ----------

def _terms(rental) -> PolicyTerms:
    """The office's current terms with the insurance type the rental was booked under (contract snapshot)."""
    return for_car(policy_terms(rental.company_id), rental.car_id).model_copy(update={"insurance_type": rental.insurance_type})


def _decide(rental_id: str, damage: Damage, terms: PolicyTerms, cost: float | None) -> DecideResponse:
    return decision_decide(DecideRequest(rental_id=rental_id, damage=damage, terms=terms, repair_cost_sar=cost))


def _fee(rental_id: str, terms: PolicyTerms, kind: FeeKind, **kw) -> FeeResponse:
    try:
        return decision_fees(FeeRequest(rental_id=rental_id, terms=terms, kind=kind, **kw))
    except ServiceError as e:
        if e.service == "decision" and e.status == 422:  # the policy has no value for this fee
            return FeeResponse(kind=kind, amount_sar=0, breakdown=[NOT_IN_CONTRACT], clause=None)
        raise


def _fuel_fee(rental, terms: PolicyTerms, missing: int) -> FeeResponse:
    """Missing fuel. The office's price per eighth when its policy gives one; otherwise the fuel itself at today's
    petrol price: (tank liters / 8) x price per litre (TGA 4801 Art. 46: the renter bears the fuel he used)."""
    if terms.fuel_fee_per_eighth_sar is not None:
        return _fee(rental.rental_id, terms, FeeKind.fuel, fuel_eighths_missing=missing)
    liters, estimated = db.tank_liters(db.get_car(rental.car_id))
    price = settings.fuel_price_sar_per_litre
    per_eighth = round(liters / 8 * price, 2)
    fee = _fee(rental.rental_id, terms.model_copy(update={"fuel_fee_per_eighth_sar": per_eighth}), FeeKind.fuel,
               fuel_eighths_missing=missing)
    tank = f"خزان {liters} لتر{' (تقديري لفئة السيارة)' if estimated else ''}"
    fee.breakdown.insert(0, f"المكتب ما حدد سعر للوقود، فنحسب الوقود الناقص بسعر اليوم: {settings.fuel_price_label} "
                            f"{price:g} ريال للتر × {tank} ÷ 8 = {per_eighth:g} ريال لكل ثُمن")
    fee.clause = None
    return fee


def _fees(rental, received_at: datetime, terms: PolicyTerms) -> list[FeeResponse]:
    """Late return (from end_at to received_at, any part of an hour is an hour), early return (whole unused days:
    a refund only if the office's policy allows one, otherwise a 0 line that says so), missing fuel against the pickup
    reading, and km over the office's daily limit (return odometer - pickup odometer). Without a pickup odometer
    extra km is not charged."""
    fees = []
    late_hours = math.ceil((received_at - rental.end_at).total_seconds() / 3600)
    if late_hours > 0:
        fees.append(_fee(rental.rental_id, terms, FeeKind.late_return, hours=late_hours))
    unused_days = unused_days_of(rental, received_at)
    if unused_days > 0:
        fees.append(_fee(rental.rental_id, terms, FeeKind.early_return, days=unused_days))
    at_pickup = rental.pickup_fuel_eighths if rental.pickup_fuel_eighths is not None else FULL_TANK
    missing = at_pickup - (rental.fuel_eighths if rental.fuel_eighths is not None else at_pickup)
    if missing > 0:
        fees.append(_fuel_fee(rental, terms, missing))
    if rental.pickup_odometer_km is not None and rental.odometer_km is not None and terms.km_limit_per_day:
        driven = max(0, rental.odometer_km - rental.pickup_odometer_km)
        days = db.rental_days(rental.start_at, rental.end_at)
        extra = driven - terms.km_limit_per_day * days
        if extra > 0:
            fees.append(_fee(rental.rental_id, terms, FeeKind.extra_km, extra_km=extra, days=days))
    return fees


def unused_days_of(rental, at: datetime) -> int:
    """Whole days left between `at` and the booked return time (a part of a day is not refunded)."""
    return max(0, math.floor((rental.end_at - at).total_seconds() / 86400))


def _refund_balance(s, rental_id: str, amount_sar: float, actor_id: str | None) -> None:
    """The report total is below 0: give the difference back on the booking payment (test provider)."""
    booking = s.scalar(select(PaymentRow).where(PaymentRow.rental_id == rental_id,
                                                PaymentRow.purpose == PaymentPurpose.booking.value,
                                                PaymentRow.status == PaymentStatus.paid.value))
    amount = round(min(amount_sar, float(booking.amount_sar)) if booking else 0, 2)
    if amount <= 0:
        return
    ref = provider.refund(booking.provider_ref, amount).provider_ref
    s.add(PaymentRow(payment_id=db._next_id(s, PaymentRow, "payment", "PAY-{:06d}"), rental_id=rental_id,
                     purpose=PaymentPurpose.return_report.value, amount_sar=Decimal(str(amount)),
                     status=PaymentStatus.refunded.value, provider_ref=ref, created_at=datetime.now(timezone.utc)))
    db._audit(s, "early_return_refunded", actor_id, {"rental_id": rental_id, "amount_sar": amount})


def _total(s, row: ReturnReportRow) -> None:
    rep = _report(s, row)
    row.renter_total_sar = Decimal(str(round(lifecycle.renter_total(rep.damages, rep.fees), 2)))


def _close_rental(s, rental_id: str, actor_id: str | None) -> None:
    """Report closed -> Tajeer contract closed (mock), rental closed, car available."""
    rental = db._get(s, RentalRow, rental_id, "rental")
    if rental.tajeer_contract_no:
        tajeer.close_contract(rental.tajeer_contract_no)
    db._move(s, rental, RentalStatus.closed, actor_id)
    s.get(CarRow, rental.car_id).status = CarStatus.available.value


# ---------- the report ----------

def create_on_receive(rental_id: str, office_user_id: str | None) -> ReturnReport:
    """Set received_at, rental -> returned, car -> awaiting_review, run /compare, verify hashes, add fees.
    The services are called before anything is stored: if one fails, the rental stays active."""
    rental = db.get_rental(rental_id)
    if rental.status is not RentalStatus.active:
        raise lifecycle.InvalidTransition(f"the office can receive an active rental, not {rental.status.value}")
    if rental.odometer_km is None:
        raise db.Conflict("return_not_sent", "the renter has not sent the return photos and readings yet")
    returned = storage.latest_photos(rental_id, PhotoStage.return_)
    missing = [v.value for v in View if v not in returned]
    if missing:
        raise db.Conflict("return_photos_missing", f"return photos missing for: {', '.join(missing)}")
    pickup = storage.latest_photos(rental_id, PhotoStage.pickup)

    # Hashes first: a tampered photo is not used (pickup) or its damages are not charged (return).
    status = {p.photo_id: storage.verify_photo(p.photo_id) for p in [*pickup.values(), *returned.values()]}
    good_pickup = {v: p for v, p in pickup.items() if status[p.photo_id] is PhotoStatus.verified}
    result = vision_compare(CompareRequest(
        rental_id=rental_id,
        pickup_photos={v: str(storage.local_file(p.url)) for v, p in good_pickup.items()},
        return_photos={v: str(storage.local_file(p.url)) for v, p in returned.items()},
    ))

    received_at = datetime.now(timezone.utc)
    terms = _terms(rental)
    fees = _fees(rental, received_at, terms)
    items = []
    for d in result.damages:
        # The browser loads photos by url, not by the file path vision read.
        d = d.model_copy(update={"photo_before": good_pickup[d.view].url if d.view in good_pickup else None,
                                 "photo_after": returned[d.view].url})
        item = ReportDamage(damage=d, status=lifecycle.damage_status(d), photo_status=status[returned[d.view].photo_id])
        if lifecycle.is_chargeable(item):  # the cap from the contract, before the office enters the repair cost
            item.decision = _decide(rental_id, d, terms, None)
        items.append(item)

    with db.session() as s:
        row = db._get(s, RentalRow, rental_id, "rental")
        db._move(s, row, RentalStatus.returned, office_user_id)
        row.received_at = received_at
        s.get(CarRow, row.car_id).status = CarStatus.awaiting_review.value
        report = ReturnReportRow(report_id=db._next_id(s, ReturnReportRow, f"report-{received_at.year}", f"RR-{received_at.year}-{{:04d}}"),
                                 rental_id=rental_id, status=ReportStatus.awaiting_office_review.value,
                                 fees=[f.model_dump(mode="json") for f in fees])
        s.add(report)
        s.flush()
        for i in items:
            s.add(ReportDamageRow(report_id=report.report_id, damage_id=i.damage.damage_id,
                                  damage=i.damage.model_dump(mode="json"), status=i.status.value,
                                  photo_status=i.photo_status.value,
                                  decision=i.decision.model_dump(mode="json") if i.decision else None))
        s.flush()
        _total(s, report)
        db._audit(s, "report_created", office_user_id, {"report_id": report.report_id, "rental_id": rental_id,
                                                        "damages": len(items), "fees": len(fees)})
        return _report(s, report)


def review_damage(report_id: str, damage_id: str, confirmed: bool, repair_cost_sar: float | None, office_user_id: str | None) -> ReturnReport:
    """lifecycle.review_damage, then decision /decide for a confirmed damage, then recompute the total."""
    with db.session() as s:
        report = _get_report(s, report_id)
        if report.status != ReportStatus.awaiting_office_review.value:
            raise lifecycle.InvalidTransition(f"damages can be reviewed while the report waits for the office, not {report.status}")
        item = s.get(ReportDamageRow, (report_id, damage_id))
        if item is None:
            raise db.NotFound("damage", damage_id)
        if item.photo_status == PhotoStatus.tampered.value and confirmed:
            raise db.Conflict("photo_tampered", "this damage is on a photo that failed the hash check: it cannot be charged")
        rental = db.get_rental(report.rental_id)
    try:
        new = lifecycle.review_damage(DamageStatus(item.status), confirmed, repair_cost_sar)
    except ValueError as e:
        if isinstance(e, lifecycle.InvalidTransition):
            raise
        raise db.Conflict("repair_cost_missing", str(e)) from e
    decision = _decide(rental.rental_id, Damage.model_validate(item.damage), _terms(rental), repair_cost_sar) if confirmed else None

    with db.session() as s:
        report = _get_report(s, report_id)
        item = s.get(ReportDamageRow, (report_id, damage_id))
        item.status = new.value
        item.repair_cost_sar = None if repair_cost_sar is None else Decimal(str(repair_cost_sar))
        item.decision = decision.model_dump(mode="json") if decision else None
        s.flush()
        _total(s, report)
        db._audit(s, "damage_reviewed", office_user_id, {"report_id": report_id, "damage_id": damage_id,
                                                         "status": new.value, "repair_cost_sar": repair_cost_sar})
        return _report(s, report)


def approve(report_id: str, office_user_id: str | None) -> ReturnReport:
    """Blocked until lifecycle.can_approve. Then lifecycle.after_office_approval(total).
    If closed straight away: close the rental (Tajeer) and set the car available."""
    with db.session() as s:
        row = _get_report(s, report_id)
        rep = _report(s, row)
        lifecycle.move_report(rep.status, ReportStatus.awaiting_renter)  # only from awaiting_office_review
        if not lifecycle.can_approve(rep.damages):
            raise db.Conflict("review_incomplete", "every damage needs the office's decision and every confirmed damage a repair cost")
        status = lifecycle.after_office_approval(rep.renter_total_sar)
        row.status, row.approved_by = status.value, office_user_id
        db._audit(s, "report_approved", office_user_id, {"report_id": report_id, "status": status.value,
                                                         "total_sar": rep.renter_total_sar})
        if status is ReportStatus.closed:
            if rep.renter_total_sar < 0:
                _refund_balance(s, row.rental_id, -rep.renter_total_sar, office_user_id)
            _close_rental(s, row.rental_id, office_user_id)
        else:
            # The office has inspected the car and it is back with them: it can be booked again now, without waiting
            # for the renter to pay the report (the office can still set it to maintenance).
            s.get(CarRow, db._get(s, RentalRow, row.rental_id, "rental").car_id).status = CarStatus.available.value
        return _report(s, row)


def dispute(report_id: str, renter_id: str | None, reason: str) -> ReturnReport:
    """awaiting_renter -> disputed."""
    if not reason.strip():
        raise db.Conflict("reason_missing", "a dispute needs a reason")
    with db.session() as s:
        row = _get_report(s, report_id)
        lifecycle.move_report(ReportStatus(row.status), ReportStatus.disputed)
        row.status, row.dispute_reason = ReportStatus.disputed.value, reason.strip()
        db._audit(s, "report_disputed", renter_id, {"report_id": report_id})
        return _report(s, row)


def resolve_dispute(report_id: str, office_user_id: str | None, amount_sar: float) -> ReturnReport:
    """The office answers the renter's dispute with the amount they agreed on, at most the amount disputed.
    0 drops the claim: report closed, rental closed, car available. More than 0: back to the renter to pay."""
    with db.session() as s:
        row = _get_report(s, report_id)
        if row.status != ReportStatus.disputed.value:
            raise db.Conflict("not_disputed", f"the report is {row.status}, not disputed")
        amount = Decimal(str(round(float(amount_sar), 2)))
        if amount < 0 or amount > row.renter_total_sar:
            raise db.Conflict("bad_amount", f"the agreed amount must be between 0 and {row.renter_total_sar} SAR")
        before = row.renter_total_sar
        status = ReportStatus.closed if amount == 0 else ReportStatus.awaiting_renter
        lifecycle.move_report(ReportStatus.disputed, status)
        row.status, row.renter_total_sar = status.value, amount
        db._audit(s, "dispute_resolved", office_user_id, {"report_id": report_id, "from_sar": float(before),
                                                          "to_sar": float(amount)})
        if status is ReportStatus.closed:
            _close_rental(s, row.rental_id, office_user_id)
        return _report(s, row)


def close_after_payment(report_id: str, actor_id: str | None = None) -> ReturnReport:
    """Called by payments when the renter paid: report -> closed, Tajeer contract closed, rental -> closed,
    car -> available (or maintenance if the office chose it)."""
    with db.session() as s:
        row = _get_report(s, report_id)
        lifecycle.move_report(ReportStatus(row.status), ReportStatus.closed)
        row.status = ReportStatus.closed.value
        _close_rental(s, row.rental_id, actor_id)
        db._audit(s, "report_closed", actor_id, {"report_id": report_id})
        return _report(s, row)
