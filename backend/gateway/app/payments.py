"""Payments — Member 4. Uses the mocked provider in integrations/payment.py.

booking:        amount = rental total; on success the booking waits for the office (requested).
return_report:  amount = report total; on success reports.close_after_payment (report, Tajeer and rental closed).
A rejected booking is refunded (db.reject_rental calls refund).
"""

from ajeer_contracts.gateway import Payment, PaymentRequest


def pay(req: PaymentRequest, renter_id: str) -> Payment:
    raise NotImplementedError


def refund(payment_id: str) -> Payment:
    raise NotImplementedError
