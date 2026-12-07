"""Extension requests — Member 4.

TGA regulation 4801, Art. 34: a rental is extended at the renter's request, after the office approves, before the
contract ends. AJEER's flow:
  renter asks for N more days -> the car must be free after the booking, the office's notice is respected, the fee comes
  from decision /fees (extend) and is paid (test payment) -> pending
  office approves -> the booking's end date and total move (approved) | office rejects -> refund (rejected)
  renter withdraws a pending request -> refund (cancelled)
The amount always comes from the decision service, never from the request.
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select

from ajeer_contracts.decision import FeeKind, FeeRequest
from ajeer_contracts.gateway import Extension, ExtensionStatus, PaymentPurpose, PaymentStatus, RentalStatus
from app import clients, db
from app.integrations import payment as provider
from app.models import ExtensionRow, PaymentRow, RentalRow
from app.terms import for_car, office_terms

EXTENDABLE = (RentalStatus.contracted.value, RentalStatus.active.value)


def _ext(row: ExtensionRow) -> Extension:
    return Extension(extension_id=row.extension_id, rental_id=row.rental_id, days=row.days,
                     current_end_at=row.current_end_at, new_end_at=row.new_end_at, amount_sar=float(row.amount_sar),
                     breakdown=row.breakdown or [], status=row.status, created_at=row.created_at)


def request(rental_id: str, renter_id: str, days: int, now: datetime | None = None) -> Extension:
    now = now or datetime.now(timezone.utc)
    rental = db.get_rental(rental_id)
    if rental.renter_id != renter_id:
        raise db.Conflict("not_your_rental", "this booking belongs to another renter")
    if rental.status.value not in EXTENDABLE:
        raise db.Conflict("not_extendable", f"a {rental.status.value} booking cannot be extended")
    if now >= rental.end_at:
        raise db.Conflict("too_late_to_extend", "the booking already ended: return the car or call the office")
    terms = for_car(office_terms(rental.company_id), rental.car_id)
    notice = terms.extension_notice_hours
    if notice and now > rental.end_at - timedelta(hours=notice):
        raise db.Conflict("too_late_to_extend", f"the office needs {notice:g} hours' notice before the return time")
    new_end = rental.end_at + timedelta(days=days)
    if not db.car_available(rental.car_id, rental.end_at, new_end):
        raise db.Conflict("car_unavailable", "the car is booked by someone else for these days")
    try:
        fee = clients.decision_fees(FeeRequest(rental_id=rental_id, terms=terms, kind=FeeKind.extend, days=days))
    except clients.ServiceError as e:
        if e.status == 422:
            raise db.Conflict("not_in_contract", "the office's policy gives no daily rate for an extension") from e
        raise
    with db.session() as s:
        if s.scalar(select(ExtensionRow).where(ExtensionRow.rental_id == rental_id,
                                               ExtensionRow.status == ExtensionStatus.pending.value)):
            raise db.Conflict("extension_pending", "an extension request is already waiting for the office")
        charged = provider.charge(rental_id, fee.amount_sar)
        if not charged.ok:
            raise db.Conflict("payment_failed", "the test payment failed")
        row = ExtensionRow(extension_id=db._next_id(s, ExtensionRow, "extension", "EXT-{:06d}"), rental_id=rental_id,
                           days=days, current_end_at=rental.end_at, new_end_at=new_end,
                           amount_sar=Decimal(str(fee.amount_sar)), breakdown=fee.breakdown,
                           status=ExtensionStatus.pending.value, created_at=now)
        s.add(row)
        s.add(PaymentRow(payment_id=db._next_id(s, PaymentRow, "payment", "PAY-{:06d}"), rental_id=rental_id,
                         purpose=PaymentPurpose.extension.value, amount_sar=Decimal(str(fee.amount_sar)),
                         status=PaymentStatus.paid.value, provider_ref=charged.provider_ref, created_at=now,
                         extension_id=row.extension_id))
        db._audit(s, "extension_requested", renter_id, {"extension_id": row.extension_id, "rental_id": rental_id,
                                                        "days": days, "amount_sar": fee.amount_sar})
        return _ext(row)


def _pending(s, extension_id: str) -> ExtensionRow:
    row = db._get(s, ExtensionRow, extension_id, "extension")
    if row.status != ExtensionStatus.pending.value:
        raise db.Conflict("extension_closed", f"the request is already {row.status}")
    return row


def _refund(s, row: ExtensionRow, actor_id: str | None) -> None:
    for p in s.scalars(select(PaymentRow).where(PaymentRow.extension_id == row.extension_id,
                                                PaymentRow.status == PaymentStatus.paid.value)):
        provider.refund(p.provider_ref, float(p.amount_sar))
        p.status = PaymentStatus.refunded.value
        db._audit(s, "payment_refunded", actor_id, {"payment_id": p.payment_id, "rental_id": row.rental_id})


def approve(extension_id: str, office_user_id: str | None) -> Extension:
    """The booking now ends at new_end_at and its total includes the extension."""
    with db.session() as s:
        row = _pending(s, extension_id)
        rental = db._get(s, RentalRow, row.rental_id, "rental")
        if rental.status not in EXTENDABLE:
            raise db.Conflict("not_extendable", f"a {rental.status} booking cannot be extended")
        if db._overlapping(s, row.current_end_at, row.new_end_at, [rental.car_id]):
            raise db.Conflict("car_unavailable", "the car was booked for these days meanwhile: reject the request")
        rental.end_at = row.new_end_at
        rental.total_sar = rental.total_sar + row.amount_sar
        row.status = ExtensionStatus.approved.value
        db._audit(s, "extension_approved", office_user_id, {"extension_id": extension_id, "rental_id": row.rental_id})
        return _ext(row)


def reject(extension_id: str, office_user_id: str | None) -> Extension:
    with db.session() as s:
        row = _pending(s, extension_id)
        _refund(s, row, office_user_id)
        row.status = ExtensionStatus.rejected.value
        db._audit(s, "extension_rejected", office_user_id, {"extension_id": extension_id, "rental_id": row.rental_id})
        return _ext(row)


def cancel(extension_id: str, renter_id: str | None) -> Extension:
    with db.session() as s:
        row = _pending(s, extension_id)
        _refund(s, row, renter_id)
        row.status = ExtensionStatus.cancelled.value
        db._audit(s, "extension_cancelled", renter_id, {"extension_id": extension_id, "rental_id": row.rental_id})
        return _ext(row)


def rental_of(extension_id: str) -> str:
    with db.session() as s:
        return db._get(s, ExtensionRow, extension_id, "extension").rental_id


def for_rental(rental_id: str) -> list[Extension]:
    with db.session() as s:
        return [_ext(r) for r in s.scalars(select(ExtensionRow).where(ExtensionRow.rental_id == rental_id)
                                           .order_by(ExtensionRow.extension_id))]


def pending_for_company(company_id: str) -> list[Extension]:
    with db.session() as s:
        rows = s.scalars(select(ExtensionRow).join(RentalRow, RentalRow.rental_id == ExtensionRow.rental_id)
                         .where(RentalRow.company_id == company_id, ExtensionRow.status == ExtensionStatus.pending.value)
                         .order_by(ExtensionRow.extension_id))
        return [_ext(r) for r in rows]
