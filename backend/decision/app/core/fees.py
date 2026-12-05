"""Fee calculator — Member 3. Plain code, every value comes from the office's PolicyTerms."""

from ajeer_contracts.decision import FeeRequest, FeeResponse


def calculate(req: FeeRequest) -> FeeResponse:
    """Dispatch on req.kind."""
    raise NotImplementedError


def extension_fee(req: FeeRequest) -> FeeResponse:
    """days x daily_rate_sar."""
    raise NotImplementedError


def early_return_fee(req: FeeRequest) -> FeeResponse:
    """Per early_return_refund."""
    raise NotImplementedError


def late_return_fee(req: FeeRequest) -> FeeResponse:
    """hours x late_fee_per_hour_sar, counted from end_at to the office's received_at."""
    raise NotImplementedError


def fuel_fee(req: FeeRequest) -> FeeResponse:
    """fuel_eighths_missing x fuel_fee_per_eighth_sar."""
    raise NotImplementedError


def extra_km_fee(req: FeeRequest) -> FeeResponse:
    """extra_km x extra_km_fee_sar (limit = km_limit_per_day x days)."""
    raise NotImplementedError
