"""Car search across offices — Member 3. Plain code.

Input: the cars, their bookings and each office's terms (sent by the gateway).
  1. available = not in maintenance and no booking overlapping [start_at, end_at]
  2. filter by city and category
  3. within_budget = daily_rate_sar <= max_daily_rate_sar (no budget -> all within)
  4. offers within budget, cheapest first
  5. none within budget / category -> alternatives=True: same category over budget first,
     then other categories within budget, cheapest first
total_sar = days x daily_rate_sar; insurance_type and deductible_sar come from the office's terms.
"""

from datetime import datetime

from ajeer_contracts.decision import Booking, CarSearchRequest, CarSearchResponse


def search(req: CarSearchRequest) -> CarSearchResponse:
    raise NotImplementedError


def is_available(car_id: str, bookings: list[Booking], start_at: datetime, end_at: datetime) -> bool:
    """True when no booking of the car overlaps [start_at, end_at]."""
    raise NotImplementedError


def rental_days(start_at: datetime, end_at: datetime) -> int:
    """Whole days, rounded up, at least 1."""
    raise NotImplementedError
