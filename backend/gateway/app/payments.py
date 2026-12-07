"""Payments — Member 4. Uses the mocked provider in integrations/payment.py.

booking:        amount = rental total; on success the booking waits for the office (requested).
return_report:  amount = report total; on success reports.close_after_payment (report, Tajeer and rental closed).
A rejected booking is refunded (db.reject_rental calls refund).
The amount always comes from the database, never from the request.
"""

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select

from ajeer_contracts.gateway import (
    Payment,
    PaymentPurpose,
    PaymentRequest,
    PaymentStatus,
    RentalStatus,
    ReportStatus,
)
from app import db, reports
from app.integrations import payment as provider
from app.models import PaymentRow, RentalRow, ReturnReportRow


def _payment(row: PaymentRow) -> Payment:
    return Payment(payment_id=row.payment_id, rental_id=row.rental_id, purpose=row.purpose,
                   amount_sar=float(row.amount_sar), status=row.status, provider_ref=row.provider_ref)


def pay(req: PaymentRequest, renter_id: str | None) -> Payment:
    with db.session() as s:
        rental = db._get(s, RentalRow, req.rental_id, "rental")
        if renter_id is not None and rental.renter_id != renter_id:
            raise db.Conflict("not_your_rental", "this booking belongs to another renter")
        if req.purpose is PaymentPurpose.booking:
            if rental.status != RentalStatus.requested.value:
                raise db.Conflict("nothing_to_pay", f"a booking is paid while it is requested, not {rental.status}")
            amount, report_id = rental.total_sar, None
        else:
            report = s.scalar(select(ReturnReportRow).where(ReturnReportRow.rental_id == rental.rental_id))
            if report is None or report.status != ReportStatus.awaiting_renter.value:
                raise db.Conflict("nothing_to_pay", "the return report is not waiting for the renter")
            amount, report_id = report.renter_total_sar, report.report_id
        paid = s.scalar(select(PaymentRow).where(PaymentRow.rental_id == rental.rental_id,
                                                 PaymentRow.purpose == req.purpose.value,
                                                 PaymentRow.status == PaymentStatus.paid.value))
        if paid is not None:
            raise db.Conflict("already_paid", f"already paid ({paid.payment_id})")
        result = provider.charge(rental.rental_id, float(amount))
        row = PaymentRow(payment_id=db._next_id(s, PaymentRow, "payment", "PAY-{:06d}"), rental_id=rental.rental_id,
                         purpose=req.purpose.value, amount_sar=Decimal(amount),
                         status=(PaymentStatus.paid if result.ok else PaymentStatus.failed).value,
                         provider_ref=result.provider_ref, created_at=datetime.now(timezone.utc))
        s.add(row)
        db._audit(s, "payment", renter_id, {"payment_id": row.payment_id, "rental_id": rental.rental_id,
                                            "purpose": req.purpose.value, "status": row.status})
        out = _payment(row)
    if report_id and out.status is PaymentStatus.paid:
        reports.close_after_payment(report_id, renter_id)
    return out


def refund(payment_id: str) -> Payment:
    with db.session() as s:
        row = db._get(s, PaymentRow, payment_id, "payment")
        if row.status != PaymentStatus.paid.value:
            raise db.Conflict("not_refundable", f"only a paid payment can be refunded, not {row.status}")
        provider.refund(row.provider_ref, float(row.amount_sar))
        row.status = PaymentStatus.refunded.value
        db._audit(s, "payment_refunded", None, {"payment_id": payment_id, "rental_id": row.rental_id})
        return _payment(row)
