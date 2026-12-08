"""Fee calculator — Member 3. Plain code, every value comes from the office's PolicyTerms.

A value the policy does not give (None in PolicyTerms) raises MissingTerm: the route answers 422,
because a fee must never be guessed.
"""

from ajeer_contracts.decision import FeeKind, FeeRequest, FeeResponse
from ajeer_contracts.policy import PolicyTerms

from app.core.clauses import find_clause


class MissingTerm(ValueError):
    """The office's policy does not give a value the fee needs."""


def calculate(req: FeeRequest) -> FeeResponse:
    """Dispatch on req.kind."""
    return {
        FeeKind.extend: extension_fee,
        FeeKind.early_return: early_return_fee,
        FeeKind.late_return: late_return_fee,
        FeeKind.fuel: fuel_fee,
        FeeKind.extra_km: extra_km_fee,
    }[req.kind](req)


def extension_fee(req: FeeRequest) -> FeeResponse:
    """days x daily_rate_sar."""
    rate = _need(req.terms, "daily_rate_sar")
    n = max(0, req.days)
    amount = n * rate
    return _resp(req, amount, [f"{_days(n)} × {_n(rate)} ريال = {_n(amount)} ريال"], "extend")


def early_return_fee(req: FeeRequest) -> FeeResponse:
    """Per early_return_refund. req.days = unused days.
    Refund allowed -> a negative amount (money back to the renter); not allowed -> 0."""
    allowed = _need(req.terms, "early_return_refund")
    n = max(0, req.days)
    if not allowed or n == 0:
        return _resp(req, 0, ["ما فيه استرداد للأيام غير المستخدمة حسب العقد" if not allowed else "ما فيه أيام غير مستخدمة"], "early_return")
    rate = _need(req.terms, "daily_rate_sar")
    amount = n * rate
    return _resp(req, -amount, [f"استرداد {_days(n)} × {_n(rate)} ريال = {_n(amount)} ريال"], "early_return")


LATE_HOURLY_MAX = 4  # TGA private car rental regulation (4801), Art. 35: hourly late charges up to 4 hours


def late_return_fee(req: FeeRequest) -> FeeResponse:
    """Late return, counted from end_at to the office's received_at (req.hours, whole hours: the gateway
    counts any part of an hour as a full hour).

    TGA, اللائحة التنفيذية لنشاط تأجير السيارات الخاصة ونشاط الوساطة في تأجير السيارات الخاصة (4801), Art. 35
    (Art. 26 of the replaced regulation 1540, same formula):
      - up to 4 hours: ((daily rate x late hours) / 24) x 2
      - over 4 hours (no extension agreed): 100% of the daily rate
    Interpretation for delays over 24 hours: each full 24 hours is one day at the daily rate, and the
    remaining hours follow the same two steps. late_fee_per_hour_sar is not used: the regulation sets the formula.
    """
    hours = max(0, req.hours)
    if hours == 0:
        return _resp(req, 0, ["ما فيه تأخير"], "late_return")
    rate = _need(req.terms, "daily_rate_sar")
    full_days, rest = divmod(hours, 24)
    steps, amount = [], 0.0
    if full_days:
        amount += full_days * rate
        steps.append(f"{_days(full_days)} × {_n(rate)} ريال = {_n(full_days * rate)} ريال")
    if rest and rest <= LATE_HOURLY_MAX:
        part = rate * rest / 24 * 2
        steps.append(f"({_n(rate)} ريال × {_hours(rest)} ÷ 24) × 2 = {_n(part)} ريال")
        amount += part
    elif rest:
        steps.append(f"تأخير أكثر من {LATE_HOURLY_MAX} ساعات = سعر يوم كامل {_n(rate)} ريال")
        amount += rate
    if len(steps) > 1:
        steps.append(f"الإجمالي {_n(amount)} ريال")
    steps.append("حسب لائحة تأجير السيارات الخاصة (هيئة النقل)، المادة 35")
    return _resp(req, amount, steps, "late_return")


def fuel_fee(req: FeeRequest) -> FeeResponse:
    """fuel_eighths_missing x fuel_fee_per_eighth_sar."""
    per = _need(req.terms, "fuel_fee_per_eighth_sar")
    n = req.fuel_eighths_missing
    amount = n * per
    step = "الخزان ممتلئ" if n == 0 else f"{n}/8 ناقص × {_n(per)} ريال = {_n(amount)} ريال"
    return _resp(req, amount, [step], "fuel")


def extra_km_fee(req: FeeRequest) -> FeeResponse:
    """extra_km x extra_km_fee_sar (limit = km_limit_per_day x days).

    req.extra_km is the distance over the limit (the gateway subtracts the limit). req.days, when set,
    is only used to show the limit in the breakdown.
    """
    per_km = _need(req.terms, "extra_km_fee_sar")
    steps = []
    if req.days and req.terms.km_limit_per_day:
        limit = req.terms.km_limit_per_day * req.days
        steps.append(f"المسموح {_n(req.terms.km_limit_per_day)} كم × {_days(req.days)} = {_n(limit)} كم")
    amount = req.extra_km * per_km
    steps.append("ما فيه كيلومترات زيادة" if req.extra_km == 0 else f"{_n(req.extra_km)} كم زيادة × {_n(per_km)} ريال = {_n(amount)} ريال")
    return _resp(req, amount, steps, "extra_km")


# ---------- helpers ----------

def _need(terms: PolicyTerms, field: str):
    value = getattr(terms, field)
    if value is None:
        raise MissingTerm(f"{terms.company_id}: policy has no {field}")
    return value


def _resp(req: FeeRequest, amount: float, steps: list[str], topic: str) -> FeeResponse:
    return FeeResponse(kind=req.kind, amount_sar=round(amount, 2), breakdown=steps, clause=find_clause(req.terms, topic))


def _n(x: float) -> str:
    """1,234 or 0.5 — no trailing .0."""
    x = round(float(x), 2)
    return f"{int(x):,}" if x == int(x) else f"{x:,.2f}".rstrip("0")


def _days(n: int) -> str:
    return "يوم" if n == 1 else "يومين" if n == 2 else f"{n} أيام" if n <= 10 else f"{n} يوم"


def _hours(n: int) -> str:
    return "ساعة" if n == 1 else "ساعتين" if n == 2 else f"{n} ساعات" if n <= 10 else f"{n} ساعة"
